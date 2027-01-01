# 18 — Coroutines, awaitables, tasks, and futures

[Roadmap](../ROADMAP.md) · [Previous · 17 — Workloads, threads, processes, and the GIL](17-workloads-threads-processes-and-the-gil.md) · [Next · 19 — How an event loop makes progress](19-how-an-event-loop-makes-progress.md)

**Goal.** Predict when an async function starts, what a task schedules, and when an await actually gives other work a turn.

## Four concepts to keep separate

| Concept | Meaning |
| --- | --- |
| Coroutine function | A function declared with `async def` whose body contains no `yield`. Calling it creates a coroutine object. |
| Coroutine object | The suspended execution created by that call. A native coroutine object can run to completion only once. |
| Awaitable | An object an `await` expression can consume, such as a coroutine, an asyncio task, a future, or an object implementing `__await__`. |
| Task and future | A future represents an eventual result or exception. A task is a future-like object that runs a coroutine and publishes its outcome. |

Calling a coroutine function evaluates its arguments and creates the coroutine object. The body has yet to run. An `async def` whose body contains `yield` instead defines an async generator function, which produces an async iterator when called.

## Direct delegation versus scheduling

Inside a running task, `await child()` runs the child's coroutine as part of that same task. The example compares that direct await with scheduling a child as a separate task that gets a turn once the caller suspends. A pending future can suspend a task until its result becomes available. A completed future already has its result, so awaiting it can continue immediately.

In the trace, `Ready callback runs` was scheduled before the direct await. It still appears after the direct path prints `Still in caller`, since nothing in that path has handed control back to the loop. `asyncio.sleep(0)` always suspends the current task and gives other work a chance to run. Here the newly scheduled task uses that turn to start and wait on the pending future.

Resolving a pending future makes the waiting task eligible to resume. The task remains unfinished until it receives a turn and runs past its await. The parent needs its own `await task` to join that outcome. Keep ownership of created tasks. Lesson 20 uses a task group to make that ownership explicit.

## Eager start is an execution choice

Python 3.14's `asyncio.create_task` accepts `eager_start`. This experiment passes both values explicitly. With `False`, task construction arranges a later loop turn. With `True`, the coroutine can start immediately and finish during task creation when it only awaits a completed future. A coroutine that blocks on a pending awaitable still yields. Code that changes to eager start can observe a different event order even when its result stays the same. When the argument is omitted, the loop's task factory can choose the behavior. [Python coroutine and task documentation](https://docs.python.org/3.14/library/asyncio-task.html)

### Worked experiment · Watch the ordering

Run from the repository root with Python 3.14. [await_and_schedule.py](../../code/part-4-concurrency/18-coroutines-awaitables-tasks-and-futures/await_and_schedule.py)

```sh
python3 code/part-4-concurrency/18-coroutines-awaitables-tasks-and-futures/await_and_schedule.py
```

```text
Calling created: CORO_CREATED
direct starts
direct resumes
Direct result: cached
Still in caller
After create_task
Ready callback runs
scheduled starts
Task pending: True
Future done, task done: True False
scheduled resumes
Task result: arrived
eager starts
eager resumes
Eager task already done: True
```

## Recap

- Calling creates a coroutine object. Awaiting it directly delegates within the current task.
- A future holds an outcome. A task drives a coroutine to produce one.
- Inspect whether an awaitable is pending to explain whether an await suspends.
- Task creation can begin execution immediately when eager start is enabled.
