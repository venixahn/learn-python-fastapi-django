# 31 — QuerySets, SQL, and performance

[Roadmap](../ROADMAP.md) · [Previous · 30 — Models, metaclasses, and migrations](30-models-metaclasses-and-migrations.md) · [Next · 32 — Transactions and concurrent writes](32-transactions-and-concurrent-writes.md)

**Goal.** Predict when Django issues SQL, prove where an N+1 comes from, and inspect which index the database chooses.

**Question.** You build a QuerySet for three books and render every title, author, and tag. The page is correct, but the database saw seven statements. Which line triggered the first statement, and where did the other six come from?

[Lesson 30](30-models-metaclasses-and-migrations.md) created the tables and the compound index. This lesson follows the operation that reads those rows.

## Evaluation is a boundary

`Book.objects.filter(...).order_by("title")` composes a query. In the example these calls issue zero SQL. Iterating normally makes Django fetch model objects and fill the QuerySet's result cache. A second full iteration over that same QuerySet uses the cached results. A new QuerySet, formed by refining the query again, needs its own evaluation. Common evaluation triggers also include `list(qs)`, `len(qs)`, and `bool(qs)`. Use `exists()` if all you need is whether a row matches, and remember later iteration may then require another query. `iterator()` is useful for fetching without populating the normal QuerySet result cache. [QuerySet evaluation](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#when-querysets-are-evaluated)

### Follow a QuerySet through two passes

```python
base = Book.objects.filter(author=author).order_by("title")
first = [book.title for book in base]
second = [book.title for book in base]
```

Start with the `base` reference. The first line constructs a QuerySet whose query describes a filter and ordering. The first comprehension asks it for instances, which makes Django execute the SELECT and fill the result cache. The second comprehension asks the same object for those results. A clone such as `base.values_list("title", flat=True)` describes a new projection and has its own evaluation.

## Resolve relations in batches

The probe renders a book title, its author name, and its tags for three books. With a plain QuerySet, one query fetches the books. Reading each `book.author` fetches an author when that book instance has no cached relation. This occurs even when all three books refer to the same author. Iterating `book.tags.all()` adds one more query per book. The total is seven.

`select_related("author")` folds the single-valued foreign key into the book query with a join. `prefetch_related("tags")` fetches the many-valued tags in a separate query and attaches matches to the book instances in Python. The projection now runs in two queries. Match the prefetch to the actual access pattern. A subsequent filtered relation query can still issue its own SQL. Batching trades fewer round trips for more rows or in-memory state, so evaluate both the query count and the result size for a larger dataset. [select_related](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-related) · [prefetch_related](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#prefetch-related)

### Account for each round trip

Read the projection loop before reading the counts.

```python
def projection(books):
    return [
        (book.title, book.author.name, tuple(sorted(tag.name for tag in book.tags.all())))
        for book in books
    ]
```

| Operation | Plain QuerySet | QuerySet with relation loading |
| --- | --- | --- |
| Load book rows | 1 SELECT | 1 SELECT joined to the author |
| Read each author's name | 3 extra SELECTs, one per instance | The join supplied the author objects |
| Iterate the three tag managers | 3 extra SELECTs | 1 batched prefetch query |
| Total for the same projection | 7 | 2 |

The key distinction is where the loop needs relation data. In the optimized case Django prepares both relations while evaluating the QuerySet. Your Python loop and returned values stay the same.

## Inspect the plan in addition to counting queries

The example asks for titles matching one author, ordered by title. The composite index from [lesson 30](30-models-metaclasses-and-migrations.md) keys rows by `author_id` then `title`. SQLite can seek to the author and read titles in order. `QuerySet.explain()` shows the database plan. In the comparison, a SQLite-specific `NOT INDEXED` clause forces the table scan and the plan reports a separate temporary sort. Actual index choice depends on backend, statistics, data distribution, and requested columns. A plan from three rows can demonstrate the shape of a query. Performance significance needs representative data. [Django explain](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#explain) · [SQLite query planner](https://www.sqlite.org/queryplanner.html#searching_and_sorting_with_a_multi_column_index)

## Worked experiment · Count, compare, explain

Follow the [Django setup](29-startup-and-the-request-lifecycle.md#setup). Run [query_books.py](../../code/part-7-django/31-querysets-sql-and-performance/query_books.py) from the repository root. It uses the same migrations as lesson 30 and captures SQL on the connection that actually serves the projection.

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

## Worked variations · Compare cache, relations, and plan

- **Keep the QuerySet object, then repeat the loop.** The first pass issues one query and the second issues zero. The equal ordered titles prove the cached iteration returned the same result.
- **Keep the projection, then change how the relation is loaded.** The fixture produces the same first tuple and the code asserts equality for the full list. The counts show the difference comes from relation loading, not a smaller projection.
- **Keep the requested rows and ordering, then force a scan.** SQLite's normal plan selects the new compound index. The comparison forces a scan and reports a separate sort. This teaches why an index can satisfy a filter and ordering together. It takes realistic data and measurement to estimate the performance difference.

## Recap

- Identify the evaluation trigger and which QuerySet instance owns the result cache.
- Match join or prefetch behavior to the relation and the access pattern.
- Use query counts to find extra round trips and query plans to inspect the work inside a statement.

## Check your understanding

A view calls `qs.exists()` on an unevaluated QuerySet and then loops over every matching book when the answer is true. If it needs all the rows whenever they exist, why might one full evaluation be a better plan?

<details>
<summary>Answer</summary>

On an unevaluated QuerySet, the existence query can answer with a small read without loading the model instances needed for the later loop. The later iteration can issue a second SELECT. Full evaluation once can establish whether the result is empty and leave those results on hand. Use an existence query when the existence answer is sufficient on its own.

</details>
