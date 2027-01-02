# 19 — How an event loop makes progress

[Roadmap](../ROADMAP.md) · [Previous · 18 — Coroutines, awaitables, tasks, and futures](18-coroutines-awaitables-tasks-and-futures.md) · [Next · 20 — Cancellation, backpressure, and shutdown](20-cancellation-backpressure-and-shutdown.md)

**Goal.** Trace an operation from waiting to runnable and show how one blocking call delays unrelated work on the same loop.

A timer should fire in 10 ms. An `async def` calls `time.sleep(0.08)` on the same event loop. Can the timer still run at 10 ms? To predict the answer, follow the part that a deadline changes. A timer creates a callback eligible to run at or after its deadline. The loop still has to finish the code currently occupying its thread.

## A loop chooses the next piece of work

Start with [the teaching scheduler](../../code/part-4-concurrency/19-how-an-event-loop-makes-progress/teaching_scheduler.py). Its two collections answer different questions. A deque holds callbacks that can run now. A heap puts the earliest timer at the front, even if it was scheduled after a later deadline. The sequence number breaks ties without comparing the callbacks themselves.

```python
while self.ready or self.timers:
    if not self.ready:
        self.now = self.timers[0][0]
    while self.timers and self.timers[0][0] <= self.now:
        _, _, callback = heappop(self.timers)
        self.ready.append(callback)
    self.ready.popleft()()
```

A callback runs until it returns. This model uses virtual time. If nothing is ready, it jumps to the next deadline. A real event loop uses a monotonic clock and can sleep until a timer or I/O gives it work, as long as it has no ready callback. The model isolates the decision about what is eligible; later sections add the socket and task bookkeeping. [Python event loop](https://docs.python.org/3.14/library/asyncio-eventloop.html)

### Worked experiment · Run another callback while a read waits

Initially there are two ready callbacks at tick 0 and one timer due at tick 1. The first ready callback prints a message and schedules a pretend read completion for tick 2. When that callback returns, the other ready callback still fits at tick 0. Only then does the scheduler advance to tick 1, and later to tick 2.

| Tick | Why it runs now |
| --- | --- |
| 0 | Both ready callbacks already have a turn. The pretend read adds a tick-2 timer. |
| 1 | The ready queue is empty, and the earliest timer is due at this tick. |
| 2 | The read's timer becomes due and its callback runs. |

Run from the repository root.

```sh
python3 code/part-4-concurrency/19-how-an-event-loop-makes-progress/teaching_scheduler.py
```

```text
0: read suspended
0: another ready callback
1: timer fired
2: read resumed
```

## Follow an actual socket read

In [tcp_and_stall.py](../../code/part-4-concurrency/19-how-an-event-loop-makes-progress/tcp_and_stall.py), the client starts `read_reply()` while the server is waiting on a gate. This makes the state reproducible. The response cannot be in the client buffer until the test opens the gate.

```python
async def read_reply():
    client_read_started.set()
    return await reader.readline()

pending = asyncio.create_task(read_reply())
# The test waits until the server has the request and the client began its read.
await request_seen.wait()
await client_read_started.wait()
print("Client read still pending:", not pending.done())
release_response.set()
print("Client received:", (await pending).decode().strip())
```

Follow this request from the application down to the socket and back:

1. With no complete line buffered, the stream reader awaits a pending future for more data. The client task suspends at that await, leaving the loop available.
2. The transport receives bytes from the socket. A selector-based loop learns that the socket is ready to read. A completion-based loop gets notified that an I/O operation completed. The transport feeds the bytes into the stream reader.
3. Feeding data makes the stream reader's waiter future ready. The event loop schedules the waiting task to continue. The task still needs a turn on the loop to check its buffer and return the line. The completed read then lets the caller awaiting `pending` proceed.

```mermaid
flowchart LR
  Read["Task awaits a stream read"] --> Wait["Pending future"]
  IO["Socket supplies bytes"] --> Buffer["Transport feeds reader"]
  Buffer --> Ready["Future ready, task scheduled"]
  Ready --> Resume["Loop runs task, reader checks buffer"]
```

The newline is the application's delimiter. TCP delivers a byte stream, so a single writer call can reach the reader in several arrivals. Bytes can wake the reader without completing the line. If the reader reaches EOF first, `readline()` can return the remaining partial line. [Python asyncio streams](https://docs.python.org/3.14/library/asyncio-stream.html)

## Compare two ways to wait

The second half of the script measures a heartbeat. Both trials register the same timer, and its callback records the elapsed time when it actually runs:

```python
finished = loop.create_future()
start = perf_counter()
loop.call_later(0.01, lambda: finished.set_result(perf_counter() - start))
if use_thread:
    await asyncio.to_thread(sleep, 0.08)
else:
    sleep(0.08)
return await finished
```

With direct sleep, the current callback or task step still owns the loop thread at 10 ms. The loop first has a turn to run the timer after sleep returns and the task awaits the still-pending `finished` future. With `to_thread`, sleep occupies a worker while the caller suspends. The loop runs the timer and completes `finished` while that worker is still sleeping. When the caller reaches `await finished` after the worker returns, the future can already be complete. This measurement records timer delay even when the overall operation still takes roughly 80 ms. Cancelling the wait does not forcibly stop a synchronous worker that has already started.

Run from the repository root. The socket uses local IPv4 loopback and an ephemeral port. Timing values vary.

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

- A due timer, a ready callback, and an executing task describe different stages.
- For a read, follow bytes into the reader, then follow the future that wakes the waiting task.
- A synchronous call on the loop delays timer callbacks and every other task that needs that thread.

## Check your understanding

A server writes `b"part"`, waits for a timer, and then writes `b" two\n"`. The client awaits `reader.readline()`. When can the client return its line? Can the server's timer fire between those arrivals on the same event loop?

<details>
<summary>Answer</summary>

The first arrival can wake the reader, but the buffer still has no newline. The client can suspend again. While both tasks are waiting, the loop can run the server's due timer. Once the newline reaches the reader and the loop runs the client task, the complete line can return. If the server closes after sending only the first bytes, EOF lets the client return that shorter line.

</details>
