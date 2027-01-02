# 22 — Build framework mechanisms by hand

[Roadmap](../ROADMAP.md) · [Previous · 21 — HTTP from the wire to a callable](21-http-from-the-wire-to-a-callable.md) · [Next · 23 — Route registration and dispatch](../part-6-fastapi/23-route-registration-and-dispatch.md)

**Goal.** Follow a JSON write through routing, validation, dependency wiring, and a SQLite transaction, then verify that a failed write leaves no partial record.

A `POST /books` arrives with a well-formed body. SQLite inserts the book, then rejects the audit write. Should the client receive 201, and would a second request see the new book? Trace the response boundary as carefully as the write boundary.

The application handles `GET /books` and `POST /books`. It uses the same `books` table and `isbn`, `title`, and `author` fields as the [reading-list importer](../part-3-python-projects/16-testing-tooling-and-releases.md). The identifier is opaque. Each field must be a nonblank string. Validation checks whitespace while preserving accepted text. Additional fields are ignored.

The four response boundaries are visible in [book_app.py](../../code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/book_app.py) and [books.py](../../code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/books.py).

```mermaid
flowchart LR
    A["HTTP scope and events"] --> B["Trace middleware"]
    B --> C["Path and method dispatch"]
    C --> D["Decode JSON and validate fields"]
    D --> E["SQLite transaction in a worker thread"]
    E --> F["Status and JSON response events"]
    F --> B
```

## Compose a dependency and register routes

`create_app(repository)` supplies a repository to two handlers through a closure. The server entry point supplies a real SQLite repository. The factory needs no database connection of its own, and the boundary also allows a test to supply an implementation with the same methods. The route table maps a path to methods, then resolves the handler. A missing path returns 404. An existing path with an unsupported method returns 405 with an `Allow` header.

`trace_middleware` wraps the dispatcher. It prints the request method and path on entry, wraps the `send` callable, and adds `x-demo-layer: trace` when it sees the response start event. It forwards every event to the server. The same wrapper sees success and error responses, since dispatch translates errors inside it.

The route table and the dependency are plain Python. This excerpt is inside the app factory, so `post_book` closes over the supplied repository.

```python
async def post_book(scope, receive):
    book = validate_book(await read_json(scope, receive))
    await asyncio.to_thread(repository.add, book)
    return 201, asdict(book)

routes = {"/books": {"GET": get_books, "POST": post_book}}
```

Dispatch looks up the path before the method. This is how the demo can distinguish a path with no handler at all from a path that exists for other methods. Once a handler is selected, the middleware still surrounds it. The wrapper can add its header at the same response-start boundary whether dispatch is sending a success or mapping an exception.

## Move from bytes to a domain object

1. Check `Content-Type` for `application/json`. The example accepts media-type parameters, decodes the body as UTF-8, and rejects other media types with 415.
2. Read request events until the final chunk and enforce the 4,096-byte limit before appending each chunk. A disconnect while reading ends this request without starting a response. A body beyond the limit gets 413.
3. Decode JSON syntax. Malformed JSON returns 400. A valid JSON value with the wrong shape returns 422. Once the fields are checked, pass a `Book` value to the repository.
4. Wait for the repository operation to finish. An existing exact ISBN receives 409. A database failure receives a generic 500. The response body is JSON and its `Content-Length` is measured in bytes.

This example handles bounded HTTP JSON requests. It has no authentication, streaming responses, WebSocket handling, or lifespan behavior. The server handles the socket and the ASGI message exchange. [ASGI HTTP message format](https://asgi.readthedocs.io/en/latest/specs/www.html#http)

## Commit before reporting success

Both the book insert and its audit event run on one SQLite connection in one transaction. SQL placeholders bind values separately from SQL text. `ON CONFLICT(isbn) DO NOTHING` makes an existing ISBN distinguishable from other database failures. The handler can send 201 only after the transaction context exits successfully, including its commit.

The connection starts with explicit `autocommit=False`. The inner `with connection` commits on success and rolls back on an exception. The outer `closing(...)` closes the connection in either case. Every repository operation creates and closes its connection in the same worker thread. The handler uses `asyncio.to_thread` so SQLite's synchronous calls do not block the event loop. SQLite still serializes writes, and cancelling the awaiting coroutine does not stop a synchronous operation already running in its thread. [SQLite transaction control](https://docs.python.org/3.14/library/sqlite3.html#transaction-control) · [Running work in threads](https://docs.python.org/3.14/library/asyncio-task.html#running-in-threads)

The repository owns the database connection inside the worker. This excerpt shows the order of operations, with the insert's SQL kept in the linked file.

```python
with closing(open_database(self.path)) as connection, connection:
    inserted = connection.execute(insert_book_sql, (book.isbn, book.title, book.author))
    if inserted.rowcount == 0:
        raise DuplicateBook(book.isbn)
    connection.execute(
        "INSERT INTO book_events (isbn, action) VALUES (?, ?)", (book.isbn, "created")
    )
```

Here `insert_book_sql` stands for the explicit parameterized SQL in the source. If the audit statement fails, Python exits the transaction context with an exception. That rolls back any book insert before control returns to dispatch. An outer loop that merely caught the exception and sent 500 without ensuring rollback could leave a misleading result.

## Verify the boundary and force a rollback

[check_app.py](../../code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/check_app.py) drives the ASGI callable with synthetic events and an isolated temporary database. It asserts status, headers, and body, plus the number of committed writes. The first request arrives in two pieces. Near the end, a fixture trigger aborts the audit insert for one ISBN after the repository has already inserted its book. The following GET uses a fresh connection. Seeing only the original book and event confirms the transaction rolled back the first insert too.

```sh
python3 code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/check_app.py
```

```text
in POST /books
out 201
body: {'isbn': '978-0441172719', 'title': 'Dune', 'author': 'Frank Herbert'}
in GET /books
out 200
body: [{'isbn': '978-0441172719', 'title': 'Dune', 'author': 'Frank Herbert'}]
in POST /books
out 400
body: {'error': 'invalid JSON'}
in POST /books
out 422
body: {'error': 'isbn must be a nonblank string'}
in POST /books
out 415
body: {'error': 'expected application/json'}
in POST /books
out 413
body: {'error': 'request body too large'}
in POST /books
out 409
body: {'error': 'isbn already exists'}
in DELETE /books
out 405
body: {'error': 'method not allowed'}
in GET /unknown
out 404
body: {'error': 'not found'}
in POST /books
in POST /books
out 500
body: {'error': 'database operation failed'}
in GET /books
out 200
body: [{'isbn': '978-0441172719', 'title': 'Dune', 'author': 'Frank Herbert'}]
rollback verified: one committed book and one event
```

The first of the two consecutive `in POST` lines belongs to the simulated disconnect. It has no corresponding response event. The second reaches SQLite and produces a 500.

### Read the transcript by locating the stopping point

| Variation | First boundary to reject it | Observed result |
| --- | --- | --- |
| Existing path and unsupported method | Route lookup | 405, includes `Allow` |
| Malformed JSON | Decoder | 400 |
| Valid JSON with invalid field | Record validation | 422 |
| Existing ISBN | Repository sees a uniqueness conflict | 409 |
| Audit statement fails after the book insert | The transaction unwinds | 500, and the follow-up GET finds only the earlier committed book |

The two checks for the last variation answer different questions. The 500 checks the public response. Querying through a fresh connection checks the outcome of the storage operation.

## Serve a database over loopback

With the Uvicorn environment from [lesson 21](21-http-from-the-wire-to-a-callable.md), run [serve.py](../../code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/serve.py) from the repository root. The database path can be an existing importer database or a new file in a temporary directory. The entry point creates missing tables. Start the server with a new database for the output below.

```sh
demo_dir=$(mktemp -d)
python code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/serve.py "$demo_dir/books.sqlite3" --port 8000
```

From a second terminal, write one book and query the collection.

```sh
curl -sS --write-out '\nstatus: %{http_code}\n' --json '{"isbn":"978-0441172719","title":"Dune","author":"Frank Herbert"}' http://127.0.0.1:8000/books
curl -sS --write-out '\nstatus: %{http_code}\n' http://127.0.0.1:8000/books
```

```text
{"isbn": "978-0441172719", "title": "Dune", "author": "Frank Herbert"}
status: 201
[{"isbn": "978-0441172719", "title": "Dune", "author": "Frank Herbert"}]
status: 200
```

Stop the server with Ctrl-C. The temporary database stays available to inspect at the path stored in `$demo_dir`.

## Connect the fetcher, importer, and HTTP service

Use the installed `reading-list` command from [lesson 16](../part-3-python-projects/16-testing-tooling-and-releases.md). The assignment below uses the path from that lesson. Replace it with the path to your installed command if you are in a new shell. Run from the repository root with the [Uvicorn environment](21-http-from-the-wire-to-a-callable.md#watch-the-same-request-through-uvicorn) active.

```sh
demo_dir=$(mktemp -d)
importer="$importer_work/consumer/bin/reading-list"
python code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/fetch_lab.py --output "$demo_dir/fetched.jsonl"
"$importer" "$demo_dir/fetched.jsonl" "$demo_dir/books.sqlite3"
python code/part-5-web-foundations/22-build-framework-mechanisms-by-hand/serve.py "$demo_dir/books.sqlite3" --port 8000
```

From another terminal, `curl -sS http://127.0.0.1:8000/books` reads the imported records. Stop the server with Ctrl-C. The [fetcher](../part-4-concurrency/20-cancellation-backpressure-and-shutdown.md) produces a file, the CLI converts it into committed rows, and the app reads those rows through the same repository it uses for request-time writes. In [lesson 23](../part-6-fastapi/23-route-registration-and-dispatch.md), route registration and request binding move into FastAPI. Keep this explicit route table in view when comparing what the framework does.

## Recap

- Routing chooses the handler. Middleware can observe or wrap both sides of dispatch. Explicit dependency wiring connects the handler to storage.
- Separate malformed JSON, invalid domain data, a known conflict, and a database failure at the response boundary.
- Verify transaction behavior by forcing a failure after the first write, then reading the committed state from a fresh connection.

## Check your understanding

Assume you change `post_book` to start a background task for `repository.add` and immediately return 201. Can a client trust the 201 to mean that the audit entry committed? What can the original version promise?

<details>
<summary>Answer</summary>

No. A response can go out while the background operation is still running, and any later failure cannot revise that status. The original handler awaits the repository call. The worker exits the transaction context and commits before the handler returns its 201 response.

</details>
