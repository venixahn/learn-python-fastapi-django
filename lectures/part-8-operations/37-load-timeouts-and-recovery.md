# 37 — Load, timeouts, and recovery

[Roadmap](../ROADMAP.md) · [Previous · 36 — Logs, metrics, and request traces](36-logs-metrics-and-request-traces.md) · [Next · 38 — Profile and fix a Python bottleneck](38-profile-and-fix-a-python-bottleneck.md)

**Goal.** Follow a deadline from an HTTP request into a stalled dependency, verify resource reclamation, and observe a request finish during graceful shutdown.

Three requests time out because an upstream stays silent. What proves that those requests gave their upstream connections back? A 504 describes the HTTP outcome. The peer can independently tell you whether the resource closed.

## Give the work a deadline and a concurrency limit

[The load probe](../../code/part-8-operations/37-load-timeouts-and-recovery/load_probe.py) starts a Uvicorn HTTP application and a small upstream fixture, both on loopback. The fixture accepts one command per connection. The `stall` command keeps the connection open and sends no result, so the test controls the fault without depending on an unavailable service. Two requests start together, and a third follows after the first pair releases its upstream connections.

The application admits at most two upstream operations at a time. An `asyncio.timeout` scope encloses both semaphore acquisition and upstream I/O, so queued work also consumes the request budget. The HTTP client's five-second timeout gives the app enough time to return its own 504. With the deadlines reversed, a client could hit its transport timeout first and receive no HTTP status from the app. The small concurrency limit protects the dependency. A separate edge or request queue limit controls how much waiting work the service accepts.

## Follow cancellation to the resource

While the upstream is stalled, the handler is suspended in a stream read. The request deadline cancels the waiting coroutine. A `finally` block closes the upstream writer, the semaphore context releases its slot, and `asyncio.timeout` converts its own cancellation to `TimeoutError` as the scope exits. Only then does the endpoint send an HTTP 504. The upstream sees EOF on all three stalled connections. A subsequent healthy request receives 200, showing that the slots remained usable. [Python asyncio timeouts](https://docs.python.org/3.14/library/asyncio-task.html#timeouts)

An external cancellation has a different owner. Let it propagate after cleanup so the caller's task group or server can react. A timeout asks cooperative code to stop at an await. It cannot interrupt a synchronous function occupying the event-loop thread, and cleanup can extend the total elapsed time beyond the configured budget. A client retry also cannot infer from 504 alone whether a remote write committed. Decide replay behavior at the operation boundary before retrying a write.

## Drain an accepted request

The `hold` command pauses behind an event instead of timing out immediately. The test waits for the fixture to receive that request, asks Uvicorn to shut down, and observes its shutdown entry point while the request is pending. Releasing the fixture lets the accepted request finish with 200 and the server then stops. The shutdown hook is an observation point in this experiment. The application uses Uvicorn's normal graceful shutdown path. A real supervisor typically initiates shutdown with a process signal. The graceful timeout bounds how long the server waits for active work. [Uvicorn server behavior](https://uvicorn.dev/server-behavior/#graceful-process-shutdown)

## Trace the state change, then vary the budget owner

This abridged section of the handler puts the concurrency slot and socket I/O under the same deadline:

```python
async with asyncio.timeout(budget), slots:
    reader, writer = await asyncio.open_connection("127.0.0.1", downstream_port)
    try:
        # Send the fixture command.
        await reader.readuntil(b"\n")
    finally:
        writer.close()
        await writer.wait_closed()
```

The endpoint acquires a slot, opens the socket, and suspends while reading. At the deadline, cancellation resumes the coroutine at the await, the `finally` closes the socket, and leaving `slots` makes capacity available again. The timeout becomes `TimeoutError` outside its own scope, where the HTTP layer turns it into 504. The upstream observes one EOF per stalled request.

**Switch to a healthy upstream reply.** The same handler reads a full line and exits without a timeout. The subsequent 200 demonstrates that the semaphore and the server can still do useful work after the failed batch.

**Start shutdown during a held request.** The held path uses a gate and a larger request budget. Wait until the upstream confirms it is holding the request, start shutdown, and then release the gate. The trace shows the accepted request finishing before the server stops. No retry is necessary in that observed run.

## Run the experiment

Follow the [shared environment setup](../part-7-django/29-startup-and-the-request-lifecycle.md#setup), then run from the repository root.

```sh
python code/part-8-operations/37-load-timeouts-and-recovery/load_probe.py
```

```text
Stalled request statuses: [504, 504, 504]
Peak downstream connections: 2
Downstream saw EOF after timeout: 3
Healthy request after timeout: 200
Request still active when shutdown began: True
In-flight request drained: 200
Server stopped: True
```

## Check your understanding

A request has already spent 180 ms waiting for a slot under a 200 ms deadline. How much application budget is left for connecting and reading? How would moving the timeout inside the semaphore change this?

<details>
<summary>Answer</summary>

About 20 ms remain, because the current timeout starts before the wait for a slot. If the timeout starts after acquisition, I/O gets its own 200 ms budget and a request can spend extra time waiting first. A separate admission or queue bound would then control that earlier wait.

</details>

## Recap

- Separate the HTTP client timeout, application deadline, and process shutdown budget.
- Observe dependency cleanup and successful recovery, along with the timeout status.
- Coordinate shutdown tests on known in-flight work and verify the final outcome.
