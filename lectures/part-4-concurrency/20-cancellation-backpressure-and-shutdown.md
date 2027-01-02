# 20 — Cancellation, backpressure, and shutdown

[Roadmap](../ROADMAP.md) · [Previous · 19 — How an event loop makes progress](19-how-an-event-loop-makes-progress.md) · [Next · 21 — HTTP from the wire to a callable](../part-5-web-foundations/21-http-from-the-wire-to-a-callable.md)

**Goal.** Fetch reading-list records with bounded concurrency and prove that a timeout, caller cancellation, or sibling failure releases a connection.

One worker waits for bytes from a server that will never reply. A second worker raises a validation error. Who owns the first worker, and what tells us that its socket actually closed? Follow the group, worker, and connection as separate scopes.

## Own a concurrent operation as a group

A task group waits for its child tasks when the surrounding block exits. If one child raises an exception other than `CancelledError`, the group normally requests cancellation of its siblings, waits for cleanup, and raises the failures together. The lab handles a `ValueError` subgroup with `except*`. Cancellation is cooperative. At a cancellation opportunity, the task raises `CancelledError` in its coroutine, so ordinary context managers and `finally` blocks can perform cleanup. Let that cancellation propagate after cleanup so the owning task group or timeout scope can finish correctly. [Python tasks and cancellation](https://docs.python.org/3.14/library/asyncio-task.html#task-groups)

## Bound active work and waiting work independently

The producer enumerates request keys and puts them on an `asyncio.Queue` with a positive `maxsize`. Worker tasks pull jobs and keep at most one request each in flight. With two workers and a queue of size one, two jobs can be running while one job waits in the queue. Another producer `put` against the full queue suspends until a worker removes a queued job. This is backpressure reaching the producer.

The worker's loop shows that the queue releases waiting space before the network request finishes.

```python
async def worker():
    while (job := await pending.get()) is not None:
        index, key = job
        results[index] = await fetch_record(host, port, key, timeout)
```

With a one-slot queue, the producer can add one pending item and then yield on the next `put`. A worker removes an item and starts its fetch, which frees the slot. The producer wakes and can refill it. When two workers are both fetching and there is one waiting item, a further put still has to wait. The successful run reports ordered results because each response is stored under its original input index.

On a successful run the producer puts one sentinel per worker after the jobs. FIFO order puts those sentinels behind all pending jobs. Workers return after seeing a sentinel, and the task group joins them. On a failed run the task group cancels the producer even if it is waiting to enqueue and the workers even if they are waiting for I/O. This example accumulates all successful results and preserves input order. The queue bounds pending jobs, while the result list still grows with input size. A long-running importer can stream results to a separate bounded consumer or persist them as it goes. [Python asyncio queues](https://docs.python.org/3.14/library/asyncio-queue.html)

## Trace a request and its deadline

The lab server listens only on the loopback interface. The application protocol is one ASCII request key ending in a newline, followed by one UTF-8 JSON record ending in a newline. Every accepted record has nonblank string fields for ISBN, title, and author. Using a small line protocol lets the example focus on task and connection lifetime before HTTP in Part 5.

Each worker runs its request inside `asyncio.timeout`, starting when it attempts the connection. Time spent in the producer's queue comes before this deadline. On expiry, the timeout requests cancellation and transforms its own cancellation into `TimeoutError` as control leaves the timeout scope. A caller's own cancellation propagates as cancellation. The async context manager begins closing the writer during unwinding and waits for it to close. A deadline initiates cleanup, so cleanup time can extend the total elapsed time. [Python asyncio timeouts](https://docs.python.org/3.14/library/asyncio-task.html#timeouts) · [Python streams](https://docs.python.org/3.14/library/asyncio-stream.html)

The connection context manager owns the writer, including the path where an await inside the caller raises.

```python
reader, writer = await asyncio.open_connection(host, port)
try:
    yield reader, writer
finally:
    writer.close()
    await writer.wait_closed()
```

A sibling failure requests cancellation of the waiting worker. The pending read unwinds through the context manager and closes the writer. Once the server reads EOF, there is independent evidence of the close. A local timeout uses the same cleanup path. It differs in who requested cancellation and what exception is reported when the timeout context exits.

### Worked experiment · Run a batch, then fail a sibling

The `wait` request has no response. The server first records that this request has reached the handler. Only then does it send an invalid record to the other worker. The resulting validation error cancels the waiting worker. The server's handler observes the waiting client's EOF, which verifies the connection has been closed independently of the client code's report.

Run from the repository root. [fetch_records.py](../../code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/fetch_records.py) · [fetch_lab.py](../../code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/fetch_lab.py)

```sh
python3 code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/fetch_lab.py
```

```text
Records in input order: ['Fluent Python', 'The Odyssey', 'Emma']
Producer hit a full queue: True
Peak connections within limit: True
Task group error: bad: invalid reading-list record
Cancelled sibling closed its connection: True
```

To feed the importer from Part 3, add `--output /path/to/fetched.jsonl`. The lab writes the three successfully fetched records as UTF-8 JSON Lines to the supplied path, replacing the file if it exists. The deliberately failing batch runs separately.

### Verify cancellation with repeatable tests

The tests verify order, backpressure, and the worker limit. They also cover a sibling failure, a per-request deadline, and cancellation from the caller. The caller-cancellation test waits for the server to acknowledge the stalled request before cancelling. Both sides use real loopback sockets. Elapsed test time varies.

Run from the repository root. [test_fetch_records.py](../../code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/test_fetch_records.py)

```sh
python3 code/part-4-concurrency/20-cancellation-backpressure-and-shutdown/test_fetch_records.py
```

```text
test_caller_cancellation_closes_connection (__main__.FetchRecordsTests.test_caller_cancellation_closes_connection) ... ok
test_deadline_closes_connection (__main__.FetchRecordsTests.test_deadline_closes_connection) ... ok
test_failed_worker_cancels_sibling (__main__.FetchRecordsTests.test_failed_worker_cancels_sibling) ... ok
test_order_backpressure_and_limit (__main__.FetchRecordsTests.test_order_backpressure_and_limit) ... ok

----------------------------------------------------------------------
Ran 4 tests in 0.301s

OK
```

| Worked test | Event that ends the wait | Evidence |
| --- | --- | --- |
| Deadline | The worker's timeout expires | The direct fetch raises `TimeoutError`, and the server sees EOF |
| Caller cancellation | The caller cancels the batch | The batch raises `CancelledError`, and the server sees EOF |
| Sibling failure | Another worker rejects malformed record data | The task group exposes a `ValueError`, and the server sees EOF |

Each case waits for evidence from both sides. Observing the exception alone would not show that a socket held by the cancelled task was closed.

## Recap

- A worker count limits in-flight jobs. A bounded queue makes the producer wait under load.
- A task group owns its workers through success and failure. Give each worker an explicit resource cleanup path.
- Coordinate test events and observe cleanup from the peer when verifying cancellation during I/O.

## Check your understanding

Assume each worker starts a two-second timeout when it takes a job from the queue. A job waits three seconds to be taken, then the remote service returns in one second. Is it late by the deadline in this program? Where would you place a deadline for the whole batch instead?

<details>
<summary>Answer</summary>

The job uses one second of its own timeout. Its three seconds in the queue came before the worker entered that scope. Put the batch deadline around the call to `fetch_many()` to include queueing, all active requests, and the group's work from the start of the operation.

</details>
