# 11 — Iterators, generators, and lazy work

[Roadmap](../ROADMAP.md) · [Previous · 10 — Protocols and object design](10-protocols-and-object-design.md) · [Next · 12 — Code objects, frames, and object lifetime](12-code-objects-frames-and-object-lifetime.md)

**Goal.** Explain where a loop's current position lives, when a lazy stage runs, and who closes a source when its consumer stops early.

A reading list might come from a collection already in memory or a stream that has only produced its first row. Both work with `for`, but they can differ in whether a second traversal begins again and whether a partially consumed traversal still owns a resource.


Suppose two readers start from the same set of pages. If one reads twice, has the other missed its first page?

```python
pages = ReadingRange(4, 7)
first = iter(pages)
second = iter(pages)
print(next(first), next(first), next(second))
```

The range supplies a distinct cursor at each `iter(pages)`. The first advances from 4 through 5, and the second still starts at 4. Passing `first` to another consumer is a different operation because `iter(first)` returns that already-advanced cursor.

## Iterable and iterator

`iter(source)` asks for an iterator. The iterator carries traversal state and provides `__next__`, which returns another item or raises `StopIteration`. An iterator implements `__iter__` by returning itself and should remain exhausted after it first raises `StopIteration`. A reusable iterable can return a new iterator from each call to `iter`, as a list or our `ReadingRange` does. A generator object is itself an iterator, with one traversal. [Python iterator types](https://docs.python.org/3.14/library/stdtypes.html#iterator-types)

The equivalent of `for item in source: visit(item)` for normal iteration and exhaustion is roughly this loop.

```python
cursor = iter(source)
while True:
    try:
        item = next(cursor)
    except StopIteration:
        break
    visit(item)
```

Only `next(cursor)` is inside the `try`. Putting the loop body in that `try` could misread a `StopIteration` raised by `visit` as exhaustion of `source`. `next(cursor, default)` converts normal exhaustion to a default value when that simplifies the consumer. [Python `for` statement](https://docs.python.org/3.14/reference/compound_stmts.html#the-for-statement)


Inside `PageIterator`, the state changes in one place.

```python
def __next__(self):
    if self.next_page >= self.stop:
        raise StopIteration
    page = self.next_page
    self.next_page += 1
    return page
```

After the three calls above, only page 6 remains on the first cursor. Iterating it again after exhaustion yields nothing, while a fresh cursor from `pages` traverses all three pages.

### Worked experiment · Two cursors, one iterable

Run from the repo root on Python 3.14. [iteration_protocol.py](../../code/part-2-collections-and-runtime/11-iterators-generators-and-lazy-work/iteration_protocol.py)

```sh
python3 code/part-2-collections-and-runtime/11-iterators-generators-and-lazy-work/iteration_protocol.py
```

```text
independent cursors: 4 5 4
iterator returns itself: True
rest of first cursor: [6]
first cursor again: []
fresh iteration: [4, 5, 6]
```

Each `iter(pages)` creates a `PageIterator` with its own stored next page. `list(first)` takes only the remainder, and `list(pages)` can start from the beginning. A consumer that needs a second pass over a one-shot input must either recreate the source or retain the data it needs.

## Generator suspension and lazy pipelines

Calling a generator function creates a generator without running the body. `next` starts execution and runs it until a `yield`, a `return` or end of the function, or an exception. `yield` returns a value to the caller and suspends execution, preserving locals and the current position. The next call continues from that position. A generator ends naturally by executing `return` or reaching the end of the body. A `StopIteration` explicitly raised inside a generator and allowed to escape becomes a `RuntimeError`. [Python yield expressions](https://docs.python.org/3.14/reference/expressions.html#yield-expressions)

In the pipeline below, the generator expression gets its outermost iterator when it is created. Lowercasing and reading titles happen when the consumer pulls values. One normalized title can require multiple source reads, since the source ignores empty lines. Lazy processing allows the consumer to stop before `Algorithms` is read.

```mermaid
flowchart LR
    A["Consumer requests a title"] --> B["Generator expression requests a source item"]
    B --> C["Source skips blanks and yields a title"]
    C --> D["Generator expression yields lowercase text"]
```

## Early exit and resource ownership

The code deliberately keeps a reference to the source generator. After `break` it is suspended inside `with stream`, with the stream still open. The iterator protocol gives `for` no automatic close operation at early exit. `contextlib.closing` calls `titles.close()` when the surrounding `with` exits. Closing this suspended generator raises `GeneratorExit` at its yield point, unwinds the generator's `with` block, and closes the stream. Ordinary statements after that block are skipped as the exception propagates out of it. Generator finalization can also trigger cleanup, but collection timing is implementation-dependent. [Python generator methods](https://docs.python.org/3.14/reference/expressions.html#generator-iterator-methods) · [Python contextlib](https://docs.python.org/3.14/library/contextlib.html#contextlib.closing)

The demonstration gives an existing in-memory stream to the generator so the caller can observe `.closed`. Closing a generator that has never been started cannot run resource-management code inside its body. When a caller opens a resource that needs a guaranteed close even if no item is requested, give that caller a `with` block around the resource. Another option is to acquire the resource inside the generator on its first step and close that generator explicitly when done.


Before reading the trace, consider each handoff in the experiment.

```python
titles = read_titles(stream)
with closing(titles):
    shortened = (title.lower() for title in titles)
    for title in shortened:
        print("first normalized title:", title)
        break
```

1. Creating `titles` leaves the generator in `GEN_CREATED`. No input has been read.
2. One pull on `shortened` makes the source enter its context and read twice. The blank line yields no value, so the next line supplies the first real title.
3. Breaking leaves both the tracking reference and the generator's frame alive. The stream stays open at its suspended yield.
4. Exiting `closing` closes `titles`, which unwinds the stream's context. Further calls to `next` show exhaustion.

### Worked experiment · Stop after the first useful line

Run from the repo root. [lazy_pipeline.py](../../code/part-2-collections-and-runtime/11-iterators-generators-and-lazy-work/lazy_pipeline.py)

```sh
python3 code/part-2-collections-and-runtime/11-iterators-generators-and-lazy-work/lazy_pipeline.py
```

```text
after call: GEN_CREATED
enter source context
read: ''
read: 'Python Data Model'
first normalized title: python data model
after break: GEN_SUSPENDED closed: False
after closing: GEN_CLOSED closed: True
next after close: no further titles
```

## Recap

- `iter` finds an iterator, `next` advances it, and `StopIteration` marks exhaustion.
- A reusable iterable can create independent cursors. A generator object carries the state of a single suspended execution.
- Trace a lazy pipeline from the consumer backward to see how much each step reads.
- Give the resource an explicit owner and close path for early exits.

## Check your understanding

How many iterations of the generator's body does this perform, and what is left?

```python
values = (number * 10 for number in (1, 2, 3))
first = iter(values)
second = iter(values)
print(next(first), next(second), list(first))
```

<details>
<summary>Answer</summary>

It prints `10 20 [30]`. Both names point to the same iterator. The two calls advance its single cursor twice, and constructing the list uses the final value.

</details>
