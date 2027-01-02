# 28 — API tests and production behavior

[Roadmap](../ROADMAP.md) · [Previous · 27 — Sync, async, streaming, and WebSockets](27-sync-async-streaming-and-websockets.md) · [Next · 29 — Startup and the request lifecycle](../part-7-django/29-startup-and-the-request-lifecycle.md)

**Goal.** Verify the reading-list API against a real temporary database, then identify where concurrent requests are waiting.

## Test the HTTP contract and inspect committed rows

[test_reading_api.py](../../code/part-6-fastapi/28-api-tests-and-production-behavior/test_reading_api.py) imports the app factory from [lesson 26](26-auth-authorization-and-api-errors.md). Each test receives a temporary SQLite database path. Entering `TestClient` starts the application's lifespan and makes requests through the ASGI stack in process. The test for imported records seeds the file with [lesson 16's importer](../part-3-python-projects/16-testing-tooling-and-releases.md) before starting the app. This exercises the same SQLite schema as the preceding lessons. [Starlette test client](https://starlette.dev/testclient/)

| Check | What the test observes |
| --- | --- |
| Imported records | `GET /books` returns the titles imported before app startup. |
| Successful write | `POST /books` returns 201 and echoes the book. A new SQLite connection sees one book, one audit event, and one owner row. |
| Owner permissions | Alice can read the record she created. Bob receives 404 for the same ISBN. |
| Rejected writes | An invalid title returns 422. A duplicate ISBN returns 409. Neither changes the committed snapshot. |
| Scoped dependency override | A request without credentials returns 401, succeeds during the override, then returns 401 after cleanup. |

FastAPI keys `app.dependency_overrides` by the original dependency callable. Overriding `current_actor` deliberately supplies a known identity and leaves routing and database behavior in place. Remove the override in `finally` so it cannot affect later requests in that app. Keep separate tests with real fixture headers to exercise the authentication branch. [FastAPI dependency overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)

Follow the [Part 6 setup](../ROADMAP.md#part-6--fastapi-in-depth) and run from the repository root. The suite prints one successful write and two rejected writes. [Lesson 27](27-sync-async-streaming-and-websockets.md) supplies the real-socket check for an aborted stream.

```sh
python -m pytest -p no:cacheprovider -q -s code/part-6-fastapi/28-api-tests-and-production-behavior/test_reading_api.py
```

```text
.Successful write: 201 {'isbn': 'example-isbn', 'title': 'Python Data Model', 'author': 'Example Author'}
.Rejected writes: 422 409
..
4 passed in 0.32s
```

## Separate worker queueing from database locking

In [contended_resources.py](../../code/part-6-fastapi/28-api-tests-and-production-behavior/contended_resources.py), two requests target the same synchronous endpoint. The first holds its worker at a gate. With one AnyIO worker token, the second request waits for the token even though an independent async `/status` can respond. With two tokens, both handlers enter before the gate opens. The script inspects the limiter's waiting count and measures the second request from submission to handler entry. It temporarily changes the limiter on this application loop and restores it afterward. [Starlette thread pool limits](https://starlette.dev/threadpool/#concurrency-limitations)

The SQLite probe opens two connections to one database. The first begins a write transaction with `BEGIN IMMEDIATE`. The second attempts the same operation and reaches its 50 ms busy timeout while the first holds the write slot. Once the first rolls back, the second starts a transaction and commits the insert. Both connections use `autocommit=True` at the Python layer and issue explicit SQL `BEGIN`, `COMMIT`, and `ROLLBACK`. The worker experiment concerns an application scheduling resource. The second experiment reveals a write limit shared by connections to the same database file. [SQLite transactions](https://sqlite.org/lang_transaction.html) · [Python SQLite transaction control](https://docs.python.org/3.14/library/sqlite3.html#transaction-control)

```sh
python code/part-6-fastapi/28-api-tests-and-production-behavior/contended_resources.py
```

```text
Worker tokens: 1; second queued: True; async peer ready: True; second entry delay: 63.5 ms
Worker tokens: 2; second queued: False; async peer ready: True; second entry delay: 0.7 ms
Second write transaction: SQLITE_BUSY after 50.7 ms
Write after releasing lock: 1
```

The timings are from one run. The probe deliberately holds resources so the waiting location is visible. A production investigation can compare queue time before handler entry, time waiting for a database connection, and time inside the transaction. Separate server workers create processes, each with its own event loop, lifespan, and in-process state. Extra workers can raise concurrency and resource use, while SQLite still serializes writers to the same file. A connection pool for a client-server database would introduce another capacity limit to measure separately. [FastAPI server worker processes](https://fastapi.tiangolo.com/deployment/server-workers/)

## Recap

- Exercise public HTTP behavior and verify database state after a response. Scope overrides to the test that needs them.
- Check where time accumulates before increasing capacity. Worker queueing and database contention can both make an endpoint slow.
- Use the transport that matches the failure you want to reproduce. In-process tests cover application behavior, and a loopback server exposes connection-level lifetimes.
