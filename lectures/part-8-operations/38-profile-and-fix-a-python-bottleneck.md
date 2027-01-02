# 38 — Profile and fix a Python bottleneck

[Roadmap](../ROADMAP.md) · [Previous · 37 — Load, timeouts, and recovery](37-load-timeouts-and-recovery.md) · [Next · 39 — Deploy and verify](39-deploy-and-verify.md)

**Goal.** Locate repeated Python work with `cProfile`, change the lookup strategy, and verify both semantics and elapsed time under the same workload.

## Keep the inputs and answers constant

Imagine the process already holds a batch of books and must resolve a long list of ISBNs in request order. The first implementation scans the book list for each requested identifier. It returns the first matching book and returns `None` for a missing key. The [profiling script](../../code/part-8-operations/38-profile-and-fix-a-python-bottleneck/profile_lookup.py) includes an absent ISBN and an extra record with a duplicate key so both behaviors can be checked.

A timing result says how long this workload took. The profiler helps locate where that time went. `cProfile.Profile.runcall` records calls to functions, and `pstats.Stats` summarizes them. Self time counts time inside a function excluding its callees. Cumulative time includes the callees. This script selects the hottest lab function by self time and prints its total call count. The scanner is expensive here because it revisits the book list thousands of times. [Python profilers](https://docs.python.org/3.14/library/profile.html)

## Index once, then verify the new behavior

The second implementation builds an ISBN-to-book dictionary at the start of the batch. `setdefault` preserves the first record for each key, and `dict.get` preserves the missing result. The script compares the full output lists in order and explicitly checks the duplicated key. The expected cost changes from repeated linear scans to one linear pass to build the index followed by average constant-time lookups. That exchanges memory for repeated work. For one lookup or a collection that changes between reads, measure whether building or maintaining an index is worth its cost. See [lesson 06](../part-2-collections-and-runtime/06-dictionaries-sets-and-hashing.md) for hash lookup behavior.

The wall-clock experiment measures five plain runs of each implementation and reports their median. Every indexed trial includes construction of the dictionary. The measurements exclude data generation and profiler overhead. Both algorithms process exactly the same objects, query sequence, misses, and duplicate. An application investigation should also check request latency, concurrency, and memory use before adopting the same change.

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

## Recap

- Use a profile to identify work worth changing, then measure the improvement separately.
- Check result order, missing values, and duplicate handling when changing a lookup strategy.
- Include index construction in the comparison when the index is built for each batch.
