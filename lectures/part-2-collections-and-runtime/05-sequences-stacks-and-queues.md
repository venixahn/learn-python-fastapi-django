# 05 — Sequences, stacks, and queues

[Roadmap](../ROADMAP.md) · [Previous · 04 — Exceptions and resource ownership](../part-1-syntax-and-semantics/04-exceptions-and-resource-ownership.md) · [Next · 06 — Dictionaries, sets, and hashing](06-dictionaries-sets-and-hashing.md)

**Goal.** Predict which references a sequence operation shares, then choose a container based on the operations you actually perform.

## An index follows a reference


When a slice creates a new list, which changes can still reach the original? Follow the outer lists separately from the chapter lists inside them.

```python
chapters = [["binding"], ["hashing"], ["iteration"]]
alias = chapters
selected = chapters[:2]
outline = tuple(chapters)

selected[0].append("scope")
selected[1] = ["sets"]
alias.append(["frames"])
```

1. The slice gets a new outer list, and the tuple gets its own fixed slots. They initially hold references to the same chapters as the original list.
2. The first mutation follows one of those shared references into the first chapter. Every container with that reference sees `"scope"`.
3. The second assignment replaces one outer slot in `selected`. The original and tuple still refer to the earlier `["hashing"]` chapter.
4. Appending to `alias` expands the original list itself. The slice and the tuple keep their original lengths.

```mermaid
flowchart LR
    C["chapters and alias"] --> B["first chapter"]
    S["selected"] --> B
    T["outline"] --> B
    S --> N["replacement second chapter"]
    C --> H["original second chapter"]
    T --> H
```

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


## Worked variations · Remove from different ends

```python
from collections import deque

stack = ["syntax", "classes"]
stack.append("descriptors")
assert stack.pop() == "descriptors"

pending = deque(["import", "validate"])
pending.append("index")
assert pending.popleft() == "import"
```

Both add at the right. The stack retrieves the newest item from that same end. The queue retrieves the oldest item from the left. In the full run, a bounded deque of size two applies a third policy. Adding a third item drops the oldest even though no explicit pop occurred. Use this behavior for recent history, where eviction is part of the design.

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


Read the timing table in two directions. At size 128, compare the three movements to separate a right-end stack from a left-end queue. Then compare each movement across both sizes. The list's right-to-right cost stays near the same scale, while both movements involving its left end become much more expensive. The deque keeps its end operations local, so its timings change far less. That comparison is stronger evidence for a queue choice than any one cell's timing.

The main signal is how the cost of touching the list's front changes as the container gets larger. This small experiment measures steady pop-and-insert cycles. It leaves other workloads such as constructing a list, searching, and indexing out of the measurements.

## Recap

- A shallow copy separates the outer positions while sharing the selected objects.
- Use a list for dense indexed access or a right-end stack, a tuple for fixed positions, and a deque for frequent work at both ends.
- When evaluating a benchmark, identify the operation measured and how its cost changes with input size.

## Check your understanding

Why do the outer container and its inner list give different answers about change?

```python
source = [[0], [1]]
snapshot = tuple(source)
source[1] = [9]
snapshot[0].append(2)
print(source)
print(snapshot)
```

<details>
<summary>Answer</summary>

The list is `[[0, 2], [9]]`. The tuple is `([0, 2], [1])`. The tuple's fixed second reference retains the original list. Both first slots still reach the mutable list updated by `append`.

</details>
