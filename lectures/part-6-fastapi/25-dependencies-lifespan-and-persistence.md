# 25 — Dependencies, lifespan, and persistence

[Roadmap](../ROADMAP.md) · [Previous · 24 — Pydantic, validation, and OpenAPI](24-pydantic-validation-and-openapi.md) · [Next · 26 — Auth, authorization, and API errors](26-auth-authorization-and-api-errors.md)

**Goal.** Trace the lifetimes of startup state, dependency results, and a database write. Verify a commit before HTTP success and a rollback after a partial write.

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

## Compare a committed write with a rolled-back write

Follow the [Part 6 setup](../ROADMAP.md#part-6--fastapi-in-depth). Run the [trace and database check](../../code/part-6-fastapi/25-dependencies-lifespan-and-persistence/dependency_lab.py) from the repository root. It creates a temporary database with the `books` and `book_events` tables from lesson 22. A test trigger forces the second insert to fail after the book has already been inserted. The final query uses a fresh connection and sees only the first book and its audit event.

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

## Recap

- Dependency wiring resolves an endpoint's inputs and can reuse a result within the current request.
- Lifespan, function-scope cleanup, and request-scope cleanup cover different intervals.
- Finish the database transaction before returning a successful write response. Read the committed state separately when testing rollback.
