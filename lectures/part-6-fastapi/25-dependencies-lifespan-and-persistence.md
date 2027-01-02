# 25 — Dependencies, lifespan, and persistence

[Roadmap](../ROADMAP.md) · [Previous · 24 — Pydantic, validation, and OpenAPI](24-pydantic-validation-and-openapi.md) · [Next · 26 — Auth, authorization, and API errors](26-auth-authorization-and-api-errors.md)

**Goal.** Trace the lifetimes of startup state, dependency results, and a database write. Verify a commit before HTTP success and a rollback after a partial write.

**Question.** The server inserts a book and then fails to write its audit event. Can HTTP already say 201? Find which piece owns the commit and which pieces merely close a resource.

[Lesson 24](24-pydantic-validation-and-openapi.md) stopped after validating a `POST /books` request and shaping its response. The write at this checkpoint uses the same three fields and adds an observable state change. The next checkpoint makes the caller part of that state.

In [lesson 22](../part-5-web-foundations/22-build-framework-mechanisms-by-hand.md), the route closure received a repository explicitly. FastAPI also supports explicit composition, but it can do the per-request wiring for you. Its dependency graph determines how the values arrive and when resource cleanup happens.

## Follow the dependency graph

`Depends(callable)` marks a callable that FastAPI should resolve. The graph is built from the endpoint signature and the signatures of its dependencies. In [dependency_lab.py](../../code/part-6-fastapi/25-dependencies-lifespan-and-persistence/dependency_lab.py), one endpoint asks for `request_resource` directly and also asks for `writer`, which needs that same resource.

```mermaid
flowchart TD
    Route["POST /books"] --> Request["request_resource"]
    Route --> Writer["writer"]
    Writer --> Request
    Request --> State["Database path from app state"]
```

At request time FastAPI resolves the nested requirements before calling the endpoint. The two edges to `request_resource` use the same cached result within one request, so both endpoint arguments reference the same dictionary. A second request enters that dependency again. The cache is per request, and `Depends(..., use_cache=False)` can opt a dependency use out of reuse when it needs a fresh value. [FastAPI sub-dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/sub-dependencies/)

The observed FastAPI 0.128.0 implementation builds dependency descriptors with `get_dependant`. During a request, `solve_dependencies` walks those descriptors, builds arguments, checks the request-local cache, and enters generator dependencies through an `AsyncExitStack`. The routing code has nested stacks for function and request scopes. These are useful source-reading landmarks for this version. [Dependency resolver source](https://github.com/fastapi/fastapi/blob/0.128.0/fastapi/dependencies/utils.py) · [Routing source](https://github.com/fastapi/fastapi/blob/0.128.0/fastapi/routing.py)

FastAPI sees two paths to `request_resource` in the signatures. The following excerpt shows the cache question without the logging.

```python
async def writer(resource: Annotated[dict, Depends(request_resource)]):
    yield resource

@app.post("/books", status_code=201)
async def add_book(
    book: Book,
    request_resource_value: Annotated[dict, Depends(request_resource)],
    writer_resource_value: Annotated[dict, Depends(writer, scope="function")],
) -> Book:
    # The full endpoint awaits write_book before returning the book.
    ...
```

First use enters `request_resource` and saves its yielded dictionary in the request-local cache. The `writer` dependency resolves its parameter to that same dictionary. The `is` comparison in the trace is checking identity, as in [lesson 01](../part-1-syntax-and-semantics/01-names-objects-and-assignment.md). A second HTTP request gets its own cache even though it finds the same path on `app.state`.

## Give different resources different owners

| Owner | Entry | Exit |
| --- | --- | --- |
| Application lifespan | Initialize the database schema and put the database path on `app.state` before serving requests. | The lifespan block exits at application shutdown. Use it to release resources that the application owns. |
| Request-scoped dependency | Enter `request_resource` before the endpoint. This is the default scope for a dependency with `yield`. | On a successful request, exit after the application has sent the response. |
| Function-scoped dependency | Enter `writer` after entering its prerequisite. | On a successful request, exit before the application starts sending its response. |
| SQLite transaction | Open the connection and insert the book and the audit event in one unit of work. | Commit when both inserts succeed or roll back if either fails. Close the connection in either case. |

The two dependency finalizers run in reverse order of entry. On success the response send events appear between the two finalizers. On the failure path in this experiment, the endpoint raises an `HTTPException`. Both dependency scopes unwind before exception handling emits the 500 response. This explains why the failed trace has a different order around the send events. [FastAPI yield dependency scopes](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/#early-exit-and-scope) · [FastAPI lifespan events](https://fastapi.tiangolo.com/advanced/events/)

Lifespan is managed per application instance. A server with several worker processes normally runs startup and shutdown in each worker. An in-process object such as a connection pool belongs to that process. Coordinate schema migrations separately when deploying multiple workers. A lifespan setup inside a test runs when `TestClient` is used as a context manager. [Starlette lifespan testing](https://starlette.dev/lifespan/#running-lifespan-in-tests)

## Commit before making a success claim

The example uses the SQLite connection as a transaction context manager and `closing` to manage the connection itself. When the audit insert fails, the exception leaves the transaction body and causes a rollback. The endpoint only returns its book after the worker verifies the commit completed. An actual deployment can replace the storage function with a repository or an ORM session, while keeping the commit boundary explicit. A commit attempted in request-scope teardown can fail after a success response has already been sent.

SQLite is synchronous. The example runs the complete unit of work in a worker thread, including opening and closing its connection on that same thread. Its request dependency carries the database path rather than an open connection. The next two lessons build on this split between handling a request and managing blocking work. [Python SQLite transaction control](https://docs.python.org/3.14/library/sqlite3.html#transaction-control-via-the-autocommit-attribute)

The worker brackets both writes with the same connection and transaction. In condensed form the important nesting is:

```python
with closing(open_database(path)) as connection:
    with connection:
        # Insert the book, then insert its audit event.
        ...
```

The inner exit controls what the next SQLite reader can see. The outer exit closes the connection. Back in the async route, the awaited worker must finish those exits before the route can return. Waiting for the worker is what connects the HTTP success path to the commit.

## Compare a committed write with a rolled-back write

Follow the [FastAPI setup](23-route-registration-and-dispatch.md#setup). Run the [trace and database check](../../code/part-6-fastapi/25-dependencies-lifespan-and-persistence/dependency_lab.py) from the repository root. It creates a temporary database with the `books` and `book_events` tables from lesson 22. A test trigger forces the second insert to fail after the book has already been inserted. The final query uses a fresh connection and sees only the first book and its audit event.

```sh
python code/part-6-fastapi/25-dependencies-lifespan-and-persistence/dependency_lab.py
```

```text
lifespan: started
request dependency: enter
function dependency: enter
endpoint: same cached resource True
db: inserted book
db: committed
function dependency: exit
send: status 201
send: final body
request dependency: exit
request dependency: enter
function dependency: enter
endpoint: same cached resource True
db: inserted book
db: rolled back
function dependency: exit
request dependency: exit
send: status 500
send: final body
fresh reader: one committed book and audit event
lifespan: stopped
```

## Worked variations · Read the two write traces

- **Normal audit insert.** Before reading the first half, place these markers in order: `db: committed`, `function dependency: exit`, `send: status 201`, `request dependency: exit`. The worker commits first. The inner dependency stack exits before the first response message. The outer stack is still active while the response is sent.
- **Audit insert raises.** The second run changes only the ISBN, activating the database trigger. There is still a `db: inserted book` marker, but the failed audit aborts the transaction and both stacks unwind before the exception path emits 500. The fresh SQLite reader sees the first request's two records only. A log line about the first insert is evidence of a statement having run, with durability established at commit.

## Recap

- Dependency wiring resolves an endpoint's inputs and can reuse a result within the current request.
- Lifespan, function-scope cleanup, and request-scope cleanup cover different intervals.
- Finish the database transaction before returning a successful write response. Read the committed state separately when testing rollback.

## Check your understanding

Suppose you move the commit into the `finally` block of the default request-scoped dependency while keeping the endpoint's 201. The commit then fails. Which observation from the successful trace predicts why the client could already have seen 201?

<details>
<summary>Answer</summary>

The trace places request-scope cleanup after the final body send on normal completion. That location is too late to choose HTTP success based on the commit outcome. Keep the commit in the awaited unit of work ahead of the successful response, and reserve cleanup for releasing what the request still holds.

</details>
