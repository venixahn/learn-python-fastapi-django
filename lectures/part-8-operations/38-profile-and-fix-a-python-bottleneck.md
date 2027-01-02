# 38 — Profile and fix a Python bottleneck

[Roadmap](../ROADMAP.md) · [Previous · 37 — Load, timeouts, and recovery](37-load-timeouts-and-recovery.md) · [Next · 39 — Deploy and verify](39-deploy-and-verify.md)

**Goal.** Locate repeated Python work with `cProfile`, change the lookup strategy, and verify both semantics and elapsed time under the same workload.

A lookup takes hundreds of milliseconds across a batch. Is the program doing expensive work per book, or repeating cheap work thousands of times? Use the call counts to decide where to read the code.

## Keep the inputs and answers constant

Imagine the process already holds a batch of books and must resolve a long list of ISBNs in request order. The first implementation scans the book list for each requested identifier. It returns the first matching book and returns `None` for a missing key. The [profiling script](../../code/part-8-operations/38-profile-and-fix-a-python-bottleneck/profile_lookup.py) includes an absent ISBN and an extra record with a duplicate key so both behaviors can be checked.

A timing result says how long this workload took. The profiler helps locate where that time went. `cProfile.Profile.runcall` records calls to functions, and `pstats.Stats` summarizes them. Self time counts time inside a function excluding its callees. Cumulative time includes the callees. This script selects the hottest lab function by self time and prints its total call count. The scanner is expensive here because it revisits the book list thousands of times. [Python profilers](https://docs.python.org/3.14/library/profile.html)

## Index once, then verify the new behavior

The second implementation builds an ISBN-to-book dictionary at the start of the batch. `setdefault` preserves the first record for each key, and `dict.get` preserves the missing result. The script compares the full output lists in order and explicitly checks the duplicated key. The expected cost changes from repeated linear scans to one linear pass to build the index followed by average constant-time lookups. That exchanges memory for repeated work. For one lookup or a collection that changes between reads, measure whether building or maintaining an index is worth its cost. See [lesson 06](../part-2-collections-and-runtime/06-dictionaries-sets-and-hashing.md) for hash lookup behavior.

The wall-clock experiment measures five plain runs of each implementation and reports their median. Every indexed trial includes construction of the dictionary. The measurements exclude data generation and profiler overhead. Both algorithms process exactly the same objects, query sequence, misses, and duplicate. An application investigation should also check request latency, concurrency, and memory use before adopting the same change.

## Work through two cases before trusting the speedup

The optimized lookup builds one index for the batch:

```python
by_isbn = {}
for book in books:
    by_isbn.setdefault(book.isbn, book)
return [by_isbn.get(isbn) for isbn in requests]
```

**Repeated request.** In the scanner, each lookup starts another walk through the list. In the indexed version, the initial pass fills the dictionary and each requested key does a new lookup against the same dictionary. The profile reports thousands of calls to `scan`, while the indexed version enters `index_batch` once. Wall-clock measurements then compare complete batches, including index construction.

**Duplicates and misses.** If two books share a key, the scanner returns the earliest one. The index uses `setdefault`, so the later record cannot replace that earliest match. A missing key yields `None` in both versions. The equality assertion compares the output lists position by position, including both cases.

## Run the experiment

Run from the repository root. The example uses Python's standard library. Timings are one measured run on CPython 3.14.4 and vary.

```sh
python code/part-8-operations/38-profile-and-fix-a-python-bottleneck/profile_lookup.py
```

```text
Workload: 6001 records, 3001 lookups
Results equal; misses: 1
Scan hottest lab function: scan, 3001 calls, 196.70 ms self
Index hottest lab function: index_batch, 1 calls, 1.47 ms self
Median outside profiler: scan 163.47 ms, index 0.63 ms
```

## Check your understanding

What changes if you build the dictionary with `by_isbn[book.isbn] = book`? Could the benchmark still look good?

<details>
<summary>Answer</summary>

Yes. Ordinary assignment gives the last record for a duplicate key, changing the result even if the timing stays fast. Run the same duplicate and miss cases through both implementations before relying on the performance change.

</details>

## Recap

- Use a profile to identify work worth changing, then measure the improvement separately.
- Check result order, missing values, and duplicate handling when changing a lookup strategy.
- Include index construction in the comparison when the index is built for each batch.
