# 18 — Coroutines, awaitables, tasks, and futures

[Roadmap](../ROADMAP.md) · [Previous · 17 — Workloads, threads, processes, and the GIL](17-workloads-threads-processes-and-the-gil.md) · [Next · 19 — How an event loop makes progress](19-how-an-event-loop-makes-progress.md)

**Goal.** Predict when an async function starts, what a task schedules, and when an await actually gives other work a turn.

A function calls `await child()` and then prints a message. Another callback is already queued on the same event loop. Which print runs first? Before answering, find the first point where any code genuinely suspends.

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

### Compare the same child with two futures

The child starts by printing a line. Its next statement puts the result's availability in charge of scheduling.

```python
async def child(label, gate):
    print(f"{label} starts")
    await gate
    print(f"{label} resumes")
    return gate.result()
```

**Variation 1 · A completed future.** The caller creates and completes `done`, then directly awaits `child("direct", done)`. The child runs both print statements inside the caller's task. Because the result is already available, no suspension gives the ready callback a turn.

**Variation 2 · A pending future.** The scheduled child starts on a later loop turn and suspends at `await gate`. The caller completes `gate` and immediately checks both objects. The result holder is done, while the child task still needs time on the loop to print and return. The separation shows up as `True False`.

```python
gate.set_result("arrived")
print("Future done, task done:", gate.done(), task.done())
print("Task result:", await task)
```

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

Trace the three boundaries in the output: creating `coroutine` prints its state before either child line, setting `gate` prints before the scheduled child resumes, and eager creation with an already-complete future can finish the final child before the parent tests its status. The cases use the same `child` function. The call site and its awaitable determine the order.

## Recap

- Calling creates a coroutine object. Awaiting it directly delegates within the current task.
- A future holds an outcome. A task drives a coroutine to produce one.
- Inspect whether an awaitable is pending to explain whether an await suspends.
- Task creation can begin execution immediately when eager start is enabled.

## Check your understanding

What would happen if the eager variant received a fresh pending future instead of `done`? Immediately after `create_task` returns, which line has the child printed and is its task done?

<details>
<summary>Answer</summary>

With eager start, the child begins immediately and prints `eager starts`. It reaches the pending future and suspends, so it has yet to print `eager resumes` and its task is unfinished. Completing that future and giving the loop another turn allows it to proceed.

</details>
