# 31 — QuerySets, SQL, and performance

[Roadmap](../ROADMAP.md) · [Previous · 30 — Models, metaclasses, and migrations](30-models-metaclasses-and-migrations.md) · [Next · 32 — Transactions and concurrent writes](32-transactions-and-concurrent-writes.md)

**Goal.** Predict when Django issues SQL, prove where an N+1 comes from, and inspect which index the database chooses.

## Evaluation is a boundary

`Book.objects.filter(...).order_by("title")` composes a query. In the example these calls issue zero SQL. Iterating normally makes Django fetch model objects and fill the QuerySet's result cache. A second full iteration over that same QuerySet uses the cached results. A new QuerySet, formed by refining the query again, needs its own evaluation. Common evaluation triggers also include `list(qs)`, `len(qs)`, and `bool(qs)`. Use `exists()` if all you need is whether a row matches, and remember later iteration may then require another query. `iterator()` is useful for fetching without populating the normal QuerySet result cache. [QuerySet evaluation](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#when-querysets-are-evaluated)

## Resolve relations in batches

The probe renders a book title, its author name, and its tags for three books. With a plain QuerySet, one query fetches the books. Reading each `book.author` fetches an author when that book instance has no cached relation. This occurs even when all three books refer to the same author. Iterating `book.tags.all()` adds one more query per book. The total is seven.

`select_related("author")` folds the single-valued foreign key into the book query with a join. `prefetch_related("tags")` fetches the many-valued tags in a separate query and attaches matches to the book instances in Python. The projection now runs in two queries. Match the prefetch to the actual access pattern. A subsequent filtered relation query can still issue its own SQL. Batching trades fewer round trips for more rows or in-memory state, so evaluate both the query count and the result size for a larger dataset. [select_related](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-related) · [prefetch_related](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#prefetch-related)

## Inspect the plan in addition to counting queries

The example asks for titles matching one author, ordered by title. The composite index from [lesson 30](30-models-metaclasses-and-migrations.md) keys rows by `author_id` then `title`. SQLite can seek to the author and read titles in order. `QuerySet.explain()` shows the database plan. In the comparison, a SQLite-specific `NOT INDEXED` clause forces the table scan and the plan reports a separate temporary sort. Actual index choice depends on backend, statistics, data distribution, and requested columns. A benchmark with three rows can demonstrate the plan shape. Performance significance needs representative data. [Django explain](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#explain) · [SQLite query planner](https://www.sqlite.org/queryplanner.html#searching_and_sorting_with_a_multi_column_index)

## Worked experiment · Count, compare, explain

Follow the [Part 7 setup](../ROADMAP.md#part-7--django-in-depth). Run [query_books.py](../../code/part-7-django/31-querysets-sql-and-performance/query_books.py) from the repository root. It uses the same migrations as lesson 30 and captures SQL on the connection that actually serves the projection.

```sh
python code/part-7-django/31-querysets-sql-and-performance/query_books.py
```

```text
build filter and order: 0 queries
iterate same QuerySet: 1 queries
iterate same QuerySet: 0 queries
plain relationship access: 7 queries
joined author and prefetched tags: 2 queries
first result: ('Emma', 'Jane Austen', ('classic',))
chosen compound index: True
forced table scan has a separate sort: True
```

The probe asserts that both projections produce the same data before comparing their query counts.

## Recap

- Identify the evaluation trigger and which QuerySet instance owns the result cache.
- Match join or prefetch behavior to the relation and the access pattern.
- Use query counts to find extra round trips and query plans to inspect the work inside a statement.
