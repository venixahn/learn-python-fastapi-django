# 19 — How an event loop makes progress

[Roadmap](../ROADMAP.md) · [Previous · 18 — Coroutines, awaitables, tasks, and futures](18-coroutines-awaitables-tasks-and-futures.md) · [Next · 20 — Cancellation, backpressure, and shutdown](20-cancellation-backpressure-and-shutdown.md)

**Goal.** Trace an operation from waiting to runnable and show how one blocking call delays unrelated work on the same loop.

## Build a model with ready work and timers

The teaching scheduler has a FIFO deque for ready callbacks and a min-heap for timers. Each timer records its deadline and a sequence number to break ties. One callback runs at a time. When the ready queue empties, the scheduler advances its simulated clock to the next deadline and makes the due timers ready.

The timer that stands in for a suspended read resumes at tick 2. An already-ready callback executes first, and a timer due at tick 1 executes while the read is suspended. This model uses virtual time and finite callbacks. The real loop uses a monotonic clock and waits for I/O and timers using platform-specific mechanisms. It also has task and future machinery, which the model skips.

### Worked experiment · Ready callbacks and timers

Run from the repository root. [teaching_scheduler.py](../../code/part-4-concurrency/19-how-an-event-loop-makes-progress/teaching_scheduler.py)

```sh
python3 code/part-4-concurrency/19-how-an-event-loop-makes-progress/teaching_scheduler.py
```

```text
0: read suspended
0: another ready callback
1: timer fired
2: read resumed
```

## Follow a real TCP read

The local server receives a line and waits for a gate before replying. Meanwhile the client starts a separate task for `reader.readline()`. The reply cannot arrive until the test releases the gate, so the client can check that its read is pending without racing a timer.

1. The client stream consumes already-buffered bytes if it has a whole line. With no line available, it waits for more data.
2. The loop can serve other ready work while the read waits. Depending on the loop implementation, the operating system reports socket readiness or completion.
3. The transport receives bytes and feeds them to the stream reader. The pending read can be woken and eventually return the complete line.

TCP sends an ordered byte stream. The newline is the application-level delimiter. A write can be split across reads, so the reader can need multiple arrivals before a complete line is available. [Python asyncio streams](https://docs.python.org/3.14/library/asyncio-stream.html) · [Python event loop](https://docs.python.org/3.14/library/asyncio-eventloop.html)

## Watch a blocking call delay a timer

Both trials schedule a 10 ms timer and perform an 80 ms sleep. Calling the blocking sleep on the event-loop thread holds up the callback until the sleep returns. Offloading that same function with `asyncio.to_thread` lets the loop dispatch the timer while the worker thread is sleeping. The thread still does its work, and cancelling the coroutine awaiting it cannot forcibly stop a thread that has already started. The useful signal here is the difference in timer delay under the same workload, and the measured values can vary.

### Worked experiment · A socket read and a heartbeat

The experiment binds an ephemeral port on local IPv4 loopback. Run from the repository root. The timer values are from one CPython 3.14.4 run. [tcp_and_stall.py](../../code/part-4-concurrency/19-how-an-event-loop-makes-progress/tcp_and_stall.py)

```sh
python3 code/part-4-concurrency/19-how-an-event-loop-makes-progress/tcp_and_stall.py
```

```text
Client read still pending: True
Client received: book record
10 ms timer with direct blocking: 80.2 ms
10 ms timer with work offloaded: 11.9 ms
```

## Recap

- Runnable work gets a turn, while a task waiting for I/O or a timer suspends.
- A stream reader waits for a newline or EOF, where it can return the remaining partial line.
- A call that blocks the loop delays timers, handlers, and other tasks on that loop.
