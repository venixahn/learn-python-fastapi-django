# 28 — API tests and production behavior

[Roadmap](../ROADMAP.md) · [Previous · 27 — Sync, async, streaming, and WebSockets](27-sync-async-streaming-and-websockets.md) · [Next · 29 — Startup and the request lifecycle](../part-7-django/29-startup-and-the-request-lifecycle.md)

**Goal.** Verify the reading-list API against a real temporary database, then identify where concurrent requests are waiting.

**Question.** The reading-list API returns the expected status for an invalid write, but the test checks nothing else. How would you prove that the existing book, owner, and audit event all stayed intact? If two valid writes later become slow, what evidence distinguishes a worker queue from the database?

## Test the HTTP contract and inspect committed rows

[test_reading_api.py](../../code/part-6-fastapi/28-api-tests-and-production-behavior/test_reading_api.py) imports the app factory from [lesson 26](26-auth-authorization-and-api-errors.md). Each test receives a temporary SQLite database path. Entering `TestClient` starts the application's lifespan and makes requests through the ASGI stack in process. The test for imported records seeds the file with [lesson 16's importer](../part-3-python-projects/16-testing-tooling-and-releases.md) before starting the app. This exercises the same SQLite schema as the preceding lessons. [Starlette test client](https://starlette.dev/testclient/)

### Follow the life of one contract test

```python
@pytest.fixture
def api(database):
    app = create_app(database)
    with TestClient(app) as client:
        yield app, client
```

1. Pytest resolves `database` to a path in the test's temporary directory. The factory holds that path for the lifespan setup.
2. Entering the client runs startup. A request goes through the actual route, dependencies, response conversion, and SQLite repository from the earlier checkpoint.
3. A second SQLite connection reads the committed rows. This makes the assertions independent of the HTTP response text. A success status alone cannot prove the expected audit event exists.
4. Leaving the client closes the lifespan. A different test receives a fresh database path and creates a new app.

The rejection test stores the state immediately after a successful create, then tries the blank-title and duplicate-ISBN variations against that same state.

```python
committed = database_contents(database)
invalid = client.post("/books", headers=ALICE, json={**BOOK, "title": " "})
assert invalid.status_code == 422
assert database_contents(database) == committed
```

The duplicate variation changes a different layer. The request body is valid, but the data conflicts with an existing row. It returns 409 and uses the same snapshot comparison.

| Check | What the test observes |
| --- | --- |
| Imported records | `GET /books` returns the titles imported before app startup. |
| Successful write | `POST /books` returns 201 and echoes the book. A new SQLite connection sees one book, one audit event, and one owner row. |
| Owner permissions | Alice can read the record she created. Bob receives 404 for the same ISBN. |
| Rejected writes | An invalid title returns 422. A duplicate ISBN returns 409. Neither changes the committed snapshot. |
| Scoped dependency override | A request without credentials returns 401, succeeds during the override, then returns 401 after cleanup. |

FastAPI keys `app.dependency_overrides` by the original dependency callable. Overriding `current_actor` deliberately supplies a known identity and leaves routing and database behavior in place. Remove the override in `finally` so it cannot affect later requests in that app. Keep separate tests with real fixture headers to exercise the authentication branch. [FastAPI dependency overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/)

Follow the [FastAPI setup](23-route-registration-and-dispatch.md#setup) and run from the repository root. The suite prints one successful write and two rejected writes. [Lesson 27](27-sync-async-streaming-and-websockets.md) supplies the real-socket check for an aborted stream.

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

Read the two kinds of contention separately. In the first run the second client has submitted its work, but the limiter reports it waiting and the handler has not started. The async peer can still answer. Adding a worker token changes that observation. In the database probe both connections already exist. The second connection reaches `BEGIN IMMEDIATE` and reports `SQLITE_BUSY` while the first holds the write transaction. Releasing that transaction changes the outcome, even though the app's worker configuration is unchanged.

The timings are from one run. The probe deliberately holds resources so the waiting location is visible. A production investigation can compare queue time before handler entry, time waiting for a database connection, and time inside the transaction. Separate server workers create processes, each with its own event loop, lifespan, and in-process state. Extra workers can raise concurrency and resource use, while SQLite still serializes writers to the same file. A connection pool for a client-server database would introduce another capacity limit to measure separately. [FastAPI server worker processes](https://fastapi.tiangolo.com/deployment/server-workers/)

## Worked variations · Swap the evidence

- **Successful create versus rejected create.** The four-test run prints 201, 422, and 409. The success assertion reads a book, event, and owner. The two rejection assertions compare all three tables with the same snapshot, covering accidental partial changes.
- **Authentication before, during, and after an override.** The test receives 401 without credentials, 200 with the temporary actor dependency, then 401 after cleanup. Use the final request as the check that the override was removed.
- **Change the constrained resource.** Moving from one to two worker tokens changes `second queued` to false. Releasing the SQLite transaction changes `SQLITE_BUSY` to a successful insert. The signals identify which queue or lock was controlling progress.

## Recap

- Exercise public HTTP behavior and verify database state after a response. Scope overrides to the test that needs them.
- Check where time accumulates before increasing capacity. Worker queueing and database contention can both make an endpoint slow.
- Use the transport that matches the failure you want to reproduce. In-process tests cover application behavior, and a loopback server exposes connection-level lifetimes.

## Check your understanding

A sync endpoint begins promptly, but a probe around its SQL write sees an error after the configured SQLite busy timeout. Increasing AnyIO worker tokens changes nothing. Which measurement points to the bottleneck, and what would verify a repair?

<details>
<summary>Answer</summary>

Prompt handler entry argues against a wait for a worker. Timing the SQL write and observing the busy timeout locate the wait at SQLite's writer lock. Reproduce with controlled concurrent transactions, shorten or coordinate the transaction holding the lock, and rerun the same workload while checking both response outcomes and committed rows.

</details>
