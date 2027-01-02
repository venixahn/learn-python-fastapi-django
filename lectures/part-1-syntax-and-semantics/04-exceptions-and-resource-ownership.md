# 04 — Exceptions and resource ownership

[Roadmap](../ROADMAP.md) · [Previous · 03 — Functions, scope, and decorators](03-functions-scope-and-decorators.md) · [Next · 05 — Sequences, stacks, and queues](../part-2-collections-and-runtime/05-sequences-stacks-and-queues.md)

**Goal.** Read an exception path, identify where cleanup belongs, and verify that a resource closes on both success and failure.

## Follow the traceback and the cause

Why does the caller see the message `invalid publication year` while still having access to the exception raised by `int`? Read the conversion boundary.

```python
def parse_year(value):
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"invalid publication year: {value!r}") from error
```

`route("today")` calls `parse_year`, where `int` fails. The parser raises an exception with a message meaningful to its callers and uses `raise ... from error` to retain the original problem as the explicit cause. The handler uses `traceback.extract_tb` to show the frames on the outward route.

```mermaid
flowchart LR
    A["route calls parse_year"] --> B["int raises ValueError"]
    B --> C["parse_year raises a new exception with the original cause"]
    C --> D["route handles it and then runs finally"]
```

| Form | Control-flow effect |
| --- | --- |
| `except ValueError as error` | Handle a compatible exception from the `try` suite and bind the exception while the handler runs. |
| `else` | Enter after the `try` suite completes normally. A handler on this `try` does not catch exceptions raised in that `else`. |
| `finally` | Run on ordinary control leaving the statement, including a handled or propagating exception or a return from the protected code. |
| Bare `raise` | Re-raise the active exception. A bare `except:` catches every exception and should be used with care because it also includes cases such as `KeyboardInterrupt`. |
| `raise NewError(...) from cause` | Set the cause explicitly. `from None` hides the implicit context in ordinary traceback display while leaving it available on the exception object. |
| `except* ValueError as group` | Handle the matching subgroup in an exception group. Other `except*` handlers get a chance at the remainder. |

`ExceptionGroup` and `except*` arrived in Python 3.11. An ordinary `except` handles an exception as a whole. An `except*` clause partitions grouped failures by type. A single `try` can use ordinary handlers or starred handlers. On Python 3.14, a multi-type handler for either form can omit the parentheses when it has no `as` binding. Keep cleanup suites straightforward. Python 3.14 emits a `SyntaxWarning` for control-flow statements such as a `return` that exits a `finally` block. [Exception handling](https://docs.python.org/3.14/reference/compound_stmts.html#the-try-statement) · [Python 3.14 language changes](https://docs.python.org/3.14/whatsnew/3.14.html#pep-758-allow-except-and-except-expressions-without-brackets)


### Worked variations · Trace normal, failed, and grouped exits

- With `"1965"`, the conversion returns, the caller's `else` prints the value, and its `finally` prints `finished`.
- With `"today"`, the conversion raises, the parser catches and chains it, and the caller's handler sees the new exception. The caller skips its `else` and still runs `finally`.
- With the two-error group, the first clause takes the `ValueError` and the second takes the `FileNotFoundError` through its `OSError` base. The two handler prints account for the whole group.

Run the [error path experiment](../../code/part-1-syntax-and-semantics/04-exceptions-and-resource-ownership/error_paths.py).

```bash
python3 -B code/part-1-syntax-and-semantics/04-exceptions-and-resource-ownership/error_paths.py
```

```text
accepted: 1965
finished
stack: route -> parse_year
cause: ValueError
error: invalid publication year: 'today'
finished
validation: ['year']
I/O or lookup subgroup handled
parenthesized: missing index
unparenthesized: matched
re-raised: missing
suppressed display context: True
```

## Put cleanup next to acquisition

A context manager gives `with` entry and exit behavior. After successful entry, the value from `__enter__` is assigned to the `as` target, if present. Python calls `__exit__` on leaving the managed block. It receives exception details if an exception reaches the boundary, and a truthy return value from that exception path suppresses the exception. Multiple items in one `with` behave as nested context managers, so their exit order is the reverse of entry.

In the example, `@contextmanager` constructs a context manager from a generator function. Statements before the single `yield` run on entry, and the yielded stream becomes the `as` value. The generator resumes on exit. Its `finally` closes the stream, including when the generator receives the exception raised by the body. Two `unittest` tests assert closure after both normal exit and a raised `ValueError`. [The with statement](https://docs.python.org/3.14/reference/compound_stmts.html#the-with-statement) · [contextlib](https://docs.python.org/3.14/library/contextlib.html#contextlib.contextmanager)


The resource example puts the cleanup around the only yield.

```python
@contextmanager
def source():
    stream = io.StringIO("Dune\n")
    print("opened")
    try:
        yield stream
    finally:
        stream.close()
        print("closed")
```

On a normal return from the managed block, the generator resumes and closes the stream before its caller receives the result. On a raised exception, the manager delivers that exception at the suspended yield, so the same cleanup runs before the outer handler observes the error. Count the first two `opened`/ `closed` pairs in the resource experiment. Each belongs to one of these tested paths.

## Read async syntax at a glance

| Form | What it means here |
| --- | --- |
| `async def collect_titles()` | A call creates a coroutine object. `asyncio.run(collect_titles())` runs it in this script. |
| `await asyncio.sleep(0)` | Wait on an awaitable and give the event loop an opportunity to run other work. An `await` can also finish immediately when its awaitable is ready. |
| `async def async_titles(...)` containing `yield` | A call creates an async generator. It can await work while producing items for an async consumer. |
| `async with async_source() as titles` | Wait for asynchronous entry and exit. Here, `@asynccontextmanager` provides both steps around the generator's `yield`. |
| `async for title in async_titles(titles)` | Iterate an async iterable. Advancing an async iterator involves awaiting its next-item operation. An async comprehension uses the same iteration protocol to collect values. |

This is enough to read an async resource example. [Part 4](../ROADMAP.md#part-4--concurrency-and-the-event-loop) follows scheduling, failure, and cancellation in detail. [Coroutine definitions and async statements](https://docs.python.org/3.14/reference/compound_stmts.html#coroutines)

Run the [resource experiment](../../code/part-1-syntax-and-semantics/04-exceptions-and-resource-ownership/resource_paths.py).

```bash
python3 -B code/part-1-syntax-and-semantics/04-exceptions-and-resource-ownership/resource_paths.py
```

```text
opened
closed
opened
closed
tests ran: 2 passed: True
opened
closed
title: Dune
async open
async comprehension: ['Dune', 'Emma']
async item: dune
async item: emma
async close
```

## Recap

- An explicit cause preserves the path from a low-level error to an application-facing exception.
- A context manager gives the acquisition and cleanup one visible owner. Verify both exit paths.
- Async syntax changes how resources are entered, exited, or advanced. Apply the same ownership questions as for sync code.

## Check your understanding

What gets printed before the caller receives the return value?

```python
def get_value():
    try:
        return 7
    finally:
        print("cleanup")

print(get_value())
```

<details>
<summary>Answer</summary>

The return expression produces `7`, then the pending return leaves the `try` through `finally`. The console shows `cleanup` first and `7` on the next line.

</details>
