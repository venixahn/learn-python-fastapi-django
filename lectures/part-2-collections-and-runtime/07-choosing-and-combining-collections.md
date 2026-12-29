# 07 — Choosing and combining collections

[Roadmap](../ROADMAP.md) · [Previous · 06 — Dictionaries, sets, and hashing](06-dictionaries-sets-and-hashing.md) · [Next · 08 — What type is and what a class is](08-type-and-classes.md)

**Goal.** Build a reading-list index that keeps import order, groups records, counts tags, and schedules books by priority.

## Decide what each collection must answer

The importer sees records in input order, encounters duplicate ISBNs, and needs four views of the data. One view finds a book by ISBN, another finds books by author, another counts tags, and the fourth chooses which book to handle next.

| Question | Structure | Rule in this lab |
| --- | --- | --- |
| Which record represents this ISBN? | `dict` | Keep the first record and the order in which distinct ISBNs arrived. |
| Which titles are by this author? | `defaultdict(list)` | Allocate a separate list the first time a group is written. |
| How often does each tag occur? | `Counter` | Count tags after deduplication so duplicate records have no effect. |
| Which title should be read next? | A list managed by `heapq` | Lower numbers run first. Break ties in import order. |

### Preserve the inputs you mean to keep

For a key already in a dict, `index.setdefault(key, record)` returns the stored value and leaves it in place. This makes the first record for each key win. A comprehension like `{book.isbn: book for book in incoming}` keeps the last value for each ISBN, with each key still in its first insertion position. That is useful when later input represents a correction. If you need only an ordered list of first appearances and will never look up a stored record by ISBN, a result list and a `seen` set also work well.

Use `defaultdict(list)` when a missing group should start with an empty list. `groups[author].append(title)` creates a list when needed. A read through subscription also creates a missing group. The lab uses `groups.get(author)` to check an optional group without changing the dictionary. Never reuse one mutable list as the default for every author. Each author needs a separate accumulator.

A `Counter` adds counts when you call `update` with an iterable of tags. Looking up an absent tag with subscription returns zero without inserting it. `most_common(n)` returns entries by count and uses first encounter order for ties. If a report requires ties in alphabetical order, implement that ordering explicitly. The lab counts occurrences, including repeated tags inside a record if present. To count at most one occurrence of a tag per book and keep the first-seen rule, deduplicate each book's tags in order with `dict.fromkeys(book.tags)` before updating.

### Choose the next item efficiently

A min-heap keeps an item with the smallest key at index zero. Its underlying list has only the heap invariant, so iterating the list does not provide full priority order. `heapify` builds the heap in linear time, `heappop` removes the minimum in logarithmic time, and `heappush` adds new work in logarithmic time. This fits repeated requests for the next item, especially if work can arrive between requests. For a complete sorted report over a fixed input, do one sort and then iterate through it.

The entries are `(priority, index, book)`. Tuple comparison first uses priority, then uses the unique import position to break ties. This preserves the selected policy and also means comparison never reaches the book objects, which have no defined ordering. The heap contains references to the same book objects as the index. Popping an entry removes it from this scheduling view only. [Collections module](https://docs.python.org/3.14/library/collections.html) · [Heap queue operations](https://docs.python.org/3.14/library/heapq.html)

## Reading-list lab

[reading_list.py](../../code/part-2-collections-and-runtime/07-choosing-and-combining-collections/reading_list.py) uses one duplicate with deliberately different data. It compares first-record and last-record policies, then builds the groupings, counts, and heap from the chosen records. Run from the repository root.

```bash
python3 code/part-2-collections-and-runtime/07-choosing-and-combining-collections/reading_list.py
```

```text
First record per ISBN: ['The Odyssey', 'Pride and Prejudice', 'Emma']
Last record per ISBN: ['Duplicate import', 'Pride and Prejudice', 'Emma']
Austen's books: ['Pride and Prejudice', 'Emma']
Unknown author: None
Unknown author was inserted: False
Top tags: [('classics', 3), ('translation', 1)]
Missing tag count: 0
Missing tag was inserted: False
Priority order with stable ties: ['Pride and Prejudice', 'Emma', 'The Odyssey']
Import order remains: ['The Odyssey', 'Pride and Prejudice', 'Emma']
```

Both Austen books have priority 1. `Pride and Prejudice` wins the tie because it arrived earlier. The priority-zero duplicate has already been discarded and therefore neither enters the heap nor contributes a `"duplicate"` tag. The same input order determines the tie between `"translation"` and `"reread"` in the top-tag output.

## Recap

- Specify duplicate and tie policies before choosing a data structure.
- Use `defaultdict` to build groups and `Counter` to count occurrences. Pay attention to how each type handles missing keys.
- Use a heap for repeated priority decisions and store an explicit tie-breaker when equal priorities must keep arrival order.
