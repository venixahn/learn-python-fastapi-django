# 05 — Sequences, stacks, and queues

[Roadmap](../ROADMAP.md) · [Previous · 04 — Exceptions and resource ownership](../part-1-syntax-and-semantics/04-exceptions-and-resource-ownership.md) · [Next · 06 — Dictionaries, sets, and hashing](06-dictionaries-sets-and-hashing.md)

**Goal.** Predict which references a sequence operation shares, then choose a container based on the operations you actually perform.

## An index follows a reference

A list holds references to objects. Indexing produces the object at that position. Assigning to a position changes the reference held by the list, while calling a method on the object can change the object itself. Negative indices count from the end, so `items[-1]` accesses the last element. An out-of-range index raises `IndexError`. Slice boundaries clip to the valid range, so `items[:100]` can return a shorter list.

For a list, `items[start:stop:step]` builds a new outer list with references to the selected elements. The stop index is exclusive. A step of `-1` with both bounds omitted produces a reversed shallow copy. A full slice and `items.copy()` give independent outer lists, so assigning to a slot in one has no effect on another. If two slots still refer to the same mutable child, both observe changes to that child.

A tuple has fixed element references after construction. `tuple(items)` gives you a fixed sequence of the objects currently in the list and those objects can still be mutable. In the example, the tuple keeps three chapters after the list grows, and it still observes changes inside the first chapter.

## Choose by the direction of work

| Operation or requirement | Useful container | Behavior |
| --- | --- | --- |
| Index frequently, slice, or revisit items in order | `list` | Direct indexing and slicing. End append is amortized constant time in CPython. |
| Fix a sequence of positions | `tuple` | Immutable sequence. Its ability to be a key also depends on the elements. |
| Last in, first out | `list` | Pair `append` with `pop()` at the right end. |
| First in, first out, or operate at both ends | `collections.deque` | Pair `append` with `popleft()` or use `appendleft` for work that must run next. |

In CPython a list stores a resizable array of references. Removing the first item shifts the remaining references, and inserting at the first position shifts them in the other direction. End operations normally avoid this shift, although an operation can occasionally resize the array. A deque is optimized for operations at both ends. Its indexing gets slower toward the middle, and subscription works with an integer index rather than a slice. To read a prefix without removing items, use `itertools.islice` on its iterator.

A bounded deque drops an item from the opposite end when an append would exceed `maxlen`. That fits a history of recent activity where old entries can expire. Use an unbounded deque when every queued job must stay until it runs. [Python sequence types](https://docs.python.org/3.14/library/stdtypes.html#sequence-types-list-tuple-range) · [Deque operations](https://docs.python.org/3.14/library/collections.html#collections.deque)

## Worked example

[sequence_behavior.py](../../code/part-2-collections-and-runtime/05-sequences-stacks-and-queues/sequence_behavior.py) compares aliasing, shallow copies, a stack, a queue, and a bounded history. The commands in this lesson run from the repository root.

```bash
python3 code/part-2-collections-and-runtime/05-sequences-stacks-and-queues/sequence_behavior.py
```

```text
Original: [['binding', 'scope'], ['hashing'], ['iteration'], ['frames']]
Slice: [['binding', 'scope'], ['sets']]
List copy: [['binding', 'scope'], ['hashing'], ['iteration']]
Tuple snapshot: (['binding', 'scope'], ['hashing'], ['iteration'])
Last chapter: ['frames']
Every second chapter: [['binding', 'scope'], ['iteration']]
Stack removes: descriptors
Queue removes: import
Queue ends: retry index
Queue prefix: ['retry', 'validate']
Bounded history: ['classes', 'descriptors']
```

The appended `"scope"` is visible through all views of the first chapter. The binding of the second chapter changes only in the slice. The extra `"frames"` chapter is visible through the alias because the alias and original are names for the same outer list.

## Measure front and back operations

[benchmark_endpoints.py](../../code/part-2-collections-and-runtime/05-sequences-stacks-and-queues/benchmark_endpoints.py) keeps each container at roughly the same size by pairing one pop with one insertion. Allocation of the initial container sits outside the timed loop. Each cell reports the median of five batches of 30,000 pairs. The result below is one observed CPython 3.14.4 run, and the absolute timings vary.

```bash
python3 code/part-2-collections-and-runtime/05-sequences-stacks-and-queues/benchmark_endpoints.py
```

```text
Median nanoseconds per pop-and-insert pair
  size  movement             list      deque
   128  right -> right         31         34
   128  left -> right          46         28
   128  right -> left          79         27
 16384  right -> right         30         32
 16384  left -> right        2377         56
 16384  right -> left        3884         31
```

The main signal is how the cost of touching the list's front changes as the container gets larger. This small experiment measures steady pop-and-insert cycles. It leaves other workloads such as constructing a list, searching, and indexing out of the measurements.

## Recap

- A shallow copy separates the outer positions while sharing the selected objects.
- Use a list for dense indexed access or a right-end stack, a tuple for fixed positions, and a deque for frequent work at both ends.
- When evaluating a benchmark, identify the operation measured and how its cost changes with input size.
