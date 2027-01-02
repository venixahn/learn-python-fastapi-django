# Python, FastAPI, and Django roadmap

This 40-lesson course assumes you can already read and write everyday Python. It starts with a quick pass through Python syntax and the runtime behavior behind it, then moves through the Python ecosystem, concurrency, FastAPI, Django, and operating both frameworks.

The format follows the Java/Spring Boot companion project. Numbered notes go in `lectures/part-N-topic/`, with matching runnable examples in `code/part-N-topic/NN-topic/`. Each lesson poses a question, runs an example, and explains the observed output. Framework lessons use a small implementation or a trace through the installed library source. Record the interpreter and dependency versions when behavior depends on them.

All 40 lessons are available. They use Python 3.14, with output captured on CPython 3.14.4. The syntax survey follows the [Python 3.14 language reference](https://docs.python.org/3.14/reference/) and its [grammar](https://docs.python.org/3.14/reference/grammar.html).

## Part 1 — Syntax review and precise semantics

Use the language reference as a coverage checklist. Give each feature a concise explanation and one small example, grouping related forms together. Introduce async, typing, and class syntax here, then revisit how they work in the corresponding deep dives. Flag syntax that depends on the Python version.

| Syntax area | What to skim | Lessons |
| --- | --- | --- |
| Source and literals | Indentation and suites, comments, line joining, identifiers and keywords, numeric and singleton literals, strings, bytes, escapes, and formatted strings | 01 |
| Expressions and assignment | Displays for lists, tuples, dicts, and sets, unpacking, indexing and slicing, attribute access, calls, operator precedence, comparisons, boolean and conditional expressions, comprehensions, generator expressions, assignment expressions, and simple, annotated, augmented, and unpacking assignments | 01–02 |
| Control flow and statements | `if`/`elif`/`else`, loops and loop `else`, `break`, `continue`, `match` patterns and guards, `pass`, `del`, `assert`, imports, `global`, and `nonlocal` | 01–03 |
| Functions and classes | `def`, `lambda`, all parameter kinds, default arguments, annotations, `return`, `yield`, `yield from`, decorators, class headers and bodies, type aliases, and type parameter lists | 03 |
| Errors, resources, and async | `raise`, `try`/`except`/`except*`/`else`/`finally`, `with`, `async def`, `await`, `async for`, `async with`, and async comprehensions | 04 |

1. **[Names, objects, and assignment](part-1-syntax-and-semantics/01-names-objects-and-assignment.md).** Follow binding, aliasing, mutation, unpacking, and `+=`. Predict which objects change after a function call.
2. **[Expressions and control flow](part-1-syntax-and-semantics/02-expressions-and-control-flow.md).** Revisit truthiness, short-circuiting, comprehensions, slicing, and pattern matching through cases where a small syntax change affects behavior.
3. **[Functions, scope, and decorators](part-1-syntax-and-semantics/03-functions-scope-and-decorators.md).** Trace argument binding, default evaluation, closures, and what a decorator receives and returns.
4. **[Exceptions and resource ownership](part-1-syntax-and-semantics/04-exceptions-and-resource-ownership.md).** Follow exceptions through a call stack, inspect tracebacks, and use context managers to make cleanup observable. Write tests for success and failure.

**Checkpoint** · Given a short, surprising Python program, predict its output and verify your reasoning with a test or debugger.

## Part 2 — Collections, objects, and execution

5. **[Sequences, stacks, and queues](part-2-collections-and-runtime/05-sequences-stacks-and-queues.md).** Compare `list`, `tuple`, and `deque`. Trace indexing, slicing, copying, and mutation. Measure how lists and deques behave when you add and remove items at either end.
6. **[Dictionaries, sets, and hashing](part-2-collections-and-runtime/06-dictionaries-sets-and-hashing.md).** Index records and deduplicate them. Explore dictionary insertion order, set operations, key requirements, and the link between `__eq__` and `__hash__` with a custom key type.
7. **[Choosing and combining collections](part-2-collections-and-runtime/07-choosing-and-combining-collections.md).** Use `Counter` for counts, `defaultdict` for grouping, and `heapq` for priority. In a reading-list lab, preserve import order, deduplicate by ISBN, group by author, and find the most common tags.

8. **[What `type` is and what a class is](part-2-collections-and-runtime/08-type-and-classes.md).** Draw the links among an instance, its class, and its metaclass. Create a simple class using both a `class` statement and three-argument `type`. Compare exact type checks with `isinstance`.
9. **[Attribute lookup, descriptors, and inheritance](part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance.md).** Explain where `obj.attr` comes from, why a method binds to an instance, how `property` works, and where `super()` looks next.
10. **[Protocols and object design](part-2-collections-and-runtime/10-protocols-and-object-design.md).** Implement a small object that supports operations such as iteration or indexing. Compare ordinary classes, dataclasses, and composition. Use class-creation hooks where they solve a concrete problem.
11. **[Iterators, generators, and lazy work](part-2-collections-and-runtime/11-iterators-generators-and-lazy-work.md).** Expand a `for` loop into protocol calls. Build a lazy pipeline, trace when it pulls data, and verify cleanup when the consumer exits early.
12. **[Code objects, frames, and object lifetime](part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime.md).** Inspect live code with `inspect` and `dis`. Use weak references and a reference cycle to investigate lifetime. Distinguish Python's language guarantees from behavior observed in your CPython build.

**Checkpoint** · Explain what happens from a class body executing to `obj.method()` running, and account for the state retained by a suspended generator.

[Python data model](https://docs.python.org/3/reference/datamodel.html)

## Part 3 — Build and maintain a Python project

13. **[Imports, packages, and entry points](part-3-python-projects/13-imports-packages-and-entry-points.md).** Trace module discovery, `sys.modules`, top-level execution, circular imports, and the difference between running a file and running a module.
14. **[Environments, dependencies, and distribution](part-3-python-projects/14-environments-dependencies-and-distribution.md).** Use `venv`, `pip`, and `pyproject.toml`. Resolve dependencies, build a wheel and source distribution, and install the wheel in a clean environment.
15. **[Typing and API boundaries](part-3-python-projects/15-typing-and-api-boundaries.md).** Use generics, `Protocol`, and `Annotated` in a small library. Compare what the type checker can prove with what needs runtime validation.
16. **[Testing, tooling, and releases](part-3-python-projects/16-testing-tooling-and-releases.md).** Use pytest, fixtures, integration tests, linting, type checking, and CI. Add useful logs and verify that the installed artifact works through its command-line entry point.

**Build** · Package a reading-list importer that streams records, validates them, and writes to SQLite. Test malformed input and rollback halfway through an import.

[Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)

## Part 4 — Concurrency and the event loop

17. **[Workloads, threads, processes, and the GIL](part-4-concurrency/17-workloads-threads-processes-and-the-gil.md).** Measure I/O-bound and CPU-bound work. Observe a race, fix it with synchronization, and interpret the results for the interpreter build you used.
18. **[Coroutines, awaitables, tasks, and futures](part-4-concurrency/18-coroutines-awaitables-tasks-and-futures.md).** Compare calling an async function, awaiting it directly, and scheduling it. Observe when `await` suspends and when it completes immediately.
19. **[How an event loop makes progress](part-4-concurrency/19-how-an-event-loop-makes-progress.md).** Build a small scheduler with ready work and timers. Then trace a real socket read in `asyncio` and reproduce a stall caused by blocking code.
20. **[Cancellation, backpressure, and shutdown](part-4-concurrency/20-cancellation-backpressure-and-shutdown.md).** Use `TaskGroup`, timeouts, bounded queues, and async context managers. Trace sibling cancellation, resource cleanup, and what happens when a producer outruns its consumer.

**Build** · Fetch records concurrently from a local test server. Give it a concurrency limit, a timeout, and a repeatable test for cancellation during I/O.

[Coroutines and tasks](https://docs.python.org/3/library/asyncio-task.html) · [CPython free threading](https://docs.python.org/3/howto/free-threading-python.html)

## Part 5 — The boundary between the web server and your code

21. **[HTTP from the wire to a callable](part-5-web-foundations/21-http-from-the-wire-to-a-callable.md).** Inspect requests and responses with `curl`. Write a minimal WSGI callable and ASGI app, and trace the messages a server exchanges with the ASGI application.
22. **[Build a few framework mechanisms by hand](part-5-web-foundations/22-build-framework-mechanisms-by-hand.md).** Add a route table, middleware, explicit dependency wiring, and error mapping. Follow a request from input validation through a SQL transaction to the response.

**Checkpoint** · Explain what the server does, what the gateway interface specifies, and where your application takes control.

**Connect the labs.** Export the records from [lesson 20](part-4-concurrency/20-cancellation-backpressure-and-shutdown.md) with `--output fetched.jsonl`. Use the installed `reading-list` command from [lesson 16](part-3-python-projects/16-testing-tooling-and-releases.md) as `reading-list fetched.jsonl books.sqlite3`. Pass that same database file to the server in [lesson 22](part-5-web-foundations/22-build-framework-mechanisms-by-hand.md) and request `GET /books` to see the imported records.

[WSGI specification](https://peps.python.org/pep-3333/) · [ASGI specification](https://asgi.readthedocs.io/en/latest/specs/main.html)

## Part 6 — FastAPI in depth

Set up a virtual environment from the repository root, then use its `python` for all six lessons. The [requirements file](../code/part-6-fastapi/requirements.txt) pins the versions used for the recorded examples.

```sh
python3 -m venv code/part-6-fastapi/.venv
. code/part-6-fastapi/.venv/bin/activate
python -m pip install -r code/part-6-fastapi/requirements.txt
```

In Windows PowerShell, activate with `code\part-6-fastapi\.venv\Scripts\Activate.ps1`. See [lesson 14](part-3-python-projects/14-environments-dependencies-and-distribution.md) if your Python installation lacks `ensurepip`.

23. **[Route registration and dispatch](part-6-fastapi/23-route-registration-and-dispatch.md).** Trace a route decorator at import time, then follow a request through Starlette routing and FastAPI endpoint invocation.
24. **[Pydantic, validation, and OpenAPI](part-6-fastapi/24-pydantic-validation-and-openapi.md).** Compare parsing, coercion, strict validation, and serialization. Inspect how request and response models affect the API contract and generated schema.
25. **[Dependencies, lifespan, and persistence](part-6-fastapi/25-dependencies-lifespan-and-persistence.md).** Trace a dependency graph. Manage a database session and transaction through success and failure. Observe when app-level and request-level resources are acquired and released.
26. **[Auth, authorization, and API errors](part-6-fastapi/26-auth-authorization-and-api-errors.md).** Distinguish identity, permissions, and input validation. Test access to an individual record and make error behavior consistent.
27. **[Sync, async, streaming, and WebSockets](part-6-fastapi/27-sync-async-streaming-and-websockets.md).** Observe where sync handlers execute, when an async handler stalls its peers, and what happens to a streaming response when a client disconnects. Give WebSockets a separate lab for connection lifetime.
28. **[API tests and production behavior](part-6-fastapi/28-api-tests-and-production-behavior.md).** Test the HTTP contract and database together, use dependency overrides where useful, then measure what happens when requests compete for workers or database connections.

**Build** · Serve the imported records through a tested reading-list API. Capture one successful write, one rejected write, and one aborted stream.

Pass the SQLite path created by [lesson 16's importer](part-3-python-projects/16-testing-tooling-and-releases.md) to the [FastAPI server in lesson 26](part-6-fastapi/26-auth-authorization-and-api-errors.md). It can serve the imported records alongside records created through its own API.

[FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) · [FastAPI concurrency](https://fastapi.tiangolo.com/async/)

## Part 7 — Django in depth

Activate the [Part 6 virtual environment](#part-6--fastapi-in-depth) from the repository root, then add the pinned [Django dependency](../code/part-7-django/requirements.txt). Parts 7 and 8 use that environment. The Django examples use the 5.2 LTS series.

```sh
python -m pip install -r code/part-7-django/requirements.txt
```

29. **[Startup and the request lifecycle](part-7-django/29-startup-and-the-request-lifecycle.md).** Trace settings, app discovery, the app registry, middleware, URL resolution, views, and responses under WSGI and ASGI.
30. **[Models, metaclasses, and migrations](part-7-django/30-models-metaclasses-and-migrations.md).** Follow a field from a class declaration through `ModelBase` and model metadata. Inspect migration operations and generated SQL. Practice a schema and data change against populated tables.
31. **[QuerySets, SQL, and performance](part-7-django/31-querysets-sql-and-performance.md).** Find where a lazy query evaluates, capture an N+1, and fix it. Compare eager-loading strategies, indexes, and query plans.
32. **[Transactions and concurrent writes](part-7-django/32-transactions-and-concurrent-writes.md).** Use database constraints and `transaction.atomic`. Reproduce a conflicting update and verify how the chosen transaction strategy handles it.
33. **[Templates, forms, sessions, and permissions](part-7-django/33-templates-forms-sessions-and-permissions.md).** Trace a browser submission through CSRF handling, validation, authorization, persistence, and redirect. Follow how the admin uses model metadata.
34. **[Testing, caching, and the sync/async boundary](part-7-django/34-testing-caching-and-the-sync-async-boundary.md).** Test views, permissions, query counts, and transaction behavior. Measure a cache's effect and trace sync adapters around middleware, views, or database access.

**Build** · Create a reading-list web UI using the same business rules as the API. Verify permissions, query counts, and migration behavior with representative data.

Seed the Django app with the same JSON Lines file used by the Python importer. The browser app stores its own sessions and ownership records, so use a separate database for each application when comparing them.

[Django middleware](https://docs.djangoproject.com/en/5.2/topics/http/middleware/) · [Django queries](https://docs.djangoproject.com/en/5.2/topics/db/queries/) · [Django async support](https://docs.djangoproject.com/en/stable/topics/async/)

## Part 8 — Diagnose and operate both applications

Use the same environment as Parts 6 and 7. Run the server exercises on loopback against disposable databases. The deployment exercise uses real server processes and applies migrations locally.

35. **[Production processes and configuration](part-8-operations/35-production-processes-and-configuration.md).** Run both applications with production-style settings. Inspect worker processes, startup and shutdown behavior, health checks, and database connection limits.
36. **[Logs, metrics, and request traces](part-8-operations/36-logs-metrics-and-request-traces.md).** Follow one slow request across application code, middleware, and SQL. Use timings and query counts to distinguish likely causes.
37. **[Load, timeouts, and recovery](part-8-operations/37-load-timeouts-and-recovery.md).** Generate concurrent traffic, introduce slow SQL or a stalled downstream service, and observe timeouts, cancellation, and shutdown during active requests.
38. **[Profile and fix a Python bottleneck](part-8-operations/38-profile-and-fix-a-python-bottleneck.md).** Reproduce a CPU or memory problem, collect a profile, make a change, and measure its effect against the same workload.
39. **[Deploy and verify](part-8-operations/39-deploy-and-verify.md).** Deploy both services with their database and configuration, apply a migration, and exercise the same HTTP checks against the deployed instances.
40. **[Final comparison](part-8-operations/40-final-comparison.md).** Trace the same write in FastAPI and Django from registration or startup through validation, authorization, transaction, and response. Diagnose a fresh failure in each and prove the fix.

**Checkpoint** · Take an unfamiliar failure, form a prediction, find the relevant source, and verify a fix with a repeatable experiment.
