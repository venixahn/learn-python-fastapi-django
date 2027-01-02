# 34 — Testing, caching, and the sync/async boundary

[Roadmap](../ROADMAP.md) · [Previous · 33 — Templates, forms, sessions, and permissions](33-templates-forms-sessions-and-permissions.md) · [Next · 35 — Production processes and configuration](../part-8-operations/35-production-processes-and-configuration.md)

**Goal.** Catch a permission regression, measure the query effect of eager loading and caching, and locate the boundary of a synchronous transaction in an ASGI application.

## Count queries through the rendered response

The [browser site](33-templates-forms-sessions-and-permissions.md) renders each book's owner. The list query uses `select_related("owner")` to bring the optional foreign-key row into the same SQL query. The check measures the entire response, including template rendering. It uses the same actor and session behavior before and after adding 12 owned books. In this setup the three queries fetch the session, the user, and the visible books with their owners. Counting all SQL catches separate owner lookups that a filter on the book table alone would miss.

The probe creates one private row as Alice, verifies its committed audit entry, and confirms Bob gets 404 at its detail URL. Django's test client exercises the view, middleware, and templates in process. The previous lesson separately enables CSRF on its test client and verifies the browser token flow. [Django test client](https://docs.djangoproject.com/en/5.2/topics/testing/tools/#the-test-client)

## A cheaper response can carry stale data

The cache example stores a count of shared records under one process-local key. `cache.get_or_set(key, load_count)` evaluates the callable at the first miss. An intervening insert changes the table. The second read uses the cached number and issues zero SQL statements. Removing the key makes the next access query the database and return the new count.

The key holds a shared count. A cache of private results would need a visibility-aware key and an eviction strategy when the underlying permissions or data change. A local-memory cache has separate state in each application process, so deleting a key there reaches only that process. A shared cache can coordinate entries across processes, and it still needs a policy for stale values. [Django low-level cache API](https://docs.djangoproject.com/en/5.2/topics/cache/#the-low-level-cache-api)

## Observe the adapter and the transaction boundary

Django guards synchronous ORM access from a thread with a running event loop. In the probe, direct `count()` raises `SynchronousOnlyOperation`. Its async counterpart `acount()` is awaitable. For a transaction, put the entire synchronous unit behind a single `sync_to_async(..., thread_sensitive=True)` call. The probe calls `create_book` this way so the book and audit event share the same synchronous transaction even though the caller is async.

The ASGI-side test client calls `/health/` with a synchronous-only middleware in the chain. The middleware records its thread and the check compares it to the running loop's thread. Django adapts sync components as needed. Async views still work with sync middleware, with an adapter and thread cost. [Django async support](https://docs.djangoproject.com/en/5.2/topics/async/)

## Run the check

Follow the [Part 7 setup](../ROADMAP.md#part-7--django-in-depth) and run [check_boundaries.py](../../code/part-7-django/34-testing-caching-and-the-sync-async-boundary/check_boundaries.py) from the repository root. It uses a fresh file database so worker threads can open their own connections to the same tables.

```sh
python code/part-7-django/34-testing-caching-and-the-sync-async-boundary/check_boundaries.py
```

```text
Browser checks: redirect, committed audit, private read denied
List queries before and after 12 owned books: 3, 3
Shared count cache: cold 1 query, warm 0, after delete 1
Warm count stayed stale until invalidation: True
Direct synchronous ORM in async context: SynchronousOnlyOperation
Async ORM count and one adapted atomic write: committed
Sync-only middleware in ASGI request used another thread: True
```

## Recap

- Measure SQL through rendering and compare queries while scaling the input set.
- Separate the performance benefit of a cache hit from the freshness of that hit.
- Keep a transaction inside a single synchronous unit when invoking it from async code.
