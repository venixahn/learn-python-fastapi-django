# Roadmap

Forty lessons for programmers who already know basic Python. Start with [lesson 01](part-1-syntax-and-semantics/01-names-objects-and-assignment.md). Use Python 3.14.

## Part 1 — Syntax review and precise semantics

Skim Python 3.14 syntax and predict what ordinary statements do.

- [01 — Names, objects, and assignment](part-1-syntax-and-semantics/01-names-objects-and-assignment.md)
- [02 — Expressions and control flow](part-1-syntax-and-semantics/02-expressions-and-control-flow.md)
- [03 — Functions, scope, and decorators](part-1-syntax-and-semantics/03-functions-scope-and-decorators.md)
- [04 — Exceptions and resource ownership](part-1-syntax-and-semantics/04-exceptions-and-resource-ownership.md)

## Part 2 — Collections, objects, and execution

Explain collection behavior, class objects, and suspended execution.

- [05 — Sequences, stacks, and queues](part-2-collections-and-runtime/05-sequences-stacks-and-queues.md)
- [06 — Dictionaries, sets, and hashing](part-2-collections-and-runtime/06-dictionaries-sets-and-hashing.md)
- [07 — Choosing and combining collections](part-2-collections-and-runtime/07-choosing-and-combining-collections.md)
- [08 — What `type` is and what a class is](part-2-collections-and-runtime/08-type-and-classes.md)
- [09 — Attribute lookup, descriptors, and inheritance](part-2-collections-and-runtime/09-attribute-lookup-descriptors-and-inheritance.md)
- [10 — Protocols and object design](part-2-collections-and-runtime/10-protocols-and-object-design.md)
- [11 — Iterators, generators, and lazy work](part-2-collections-and-runtime/11-iterators-generators-and-lazy-work.md)
- [12 — Code objects, frames, and object lifetime](part-2-collections-and-runtime/12-code-objects-frames-and-object-lifetime.md)

## Part 3 — Build and maintain a Python project

Build and test an installable reading-list importer.

- [13 — Imports, packages, and entry points](part-3-python-projects/13-imports-packages-and-entry-points.md)
- [14 — Environments, dependencies, and distribution](part-3-python-projects/14-environments-dependencies-and-distribution.md)
- [15 — Typing and API boundaries](part-3-python-projects/15-typing-and-api-boundaries.md)
- [16 — Testing, tooling, and releases](part-3-python-projects/16-testing-tooling-and-releases.md)

## Part 4 — Concurrency and the event loop

Run bounded concurrent work and verify cleanup.

- [17 — Workloads, threads, processes, and the GIL](part-4-concurrency/17-workloads-threads-processes-and-the-gil.md)
- [18 — Coroutines, awaitables, tasks, and futures](part-4-concurrency/18-coroutines-awaitables-tasks-and-futures.md)
- [19 — How an event loop makes progress](part-4-concurrency/19-how-an-event-loop-makes-progress.md)
- [20 — Cancellation, backpressure, and shutdown](part-4-concurrency/20-cancellation-backpressure-and-shutdown.md)

## Part 5 — The boundary between the web server and your code

Follow an HTTP request into a Python application.

- [21 — HTTP from the wire to a callable](part-5-web-foundations/21-http-from-the-wire-to-a-callable.md)
- [22 — Build a few framework mechanisms by hand](part-5-web-foundations/22-build-framework-mechanisms-by-hand.md)

## Part 6 — FastAPI in depth

Build and test the reading-list JSON API.

- [23 — Route registration and dispatch](part-6-fastapi/23-route-registration-and-dispatch.md)
- [24 — Pydantic, validation, and OpenAPI](part-6-fastapi/24-pydantic-validation-and-openapi.md)
- [25 — Dependencies, lifespan, and persistence](part-6-fastapi/25-dependencies-lifespan-and-persistence.md)
- [26 — Auth, authorization, and API errors](part-6-fastapi/26-auth-authorization-and-api-errors.md)
- [27 — Sync, async, streaming, and WebSockets](part-6-fastapi/27-sync-async-streaming-and-websockets.md)
- [28 — API tests and production behavior](part-6-fastapi/28-api-tests-and-production-behavior.md)

## Part 7 — Django in depth

Build the browser workflow and inspect its queries and transactions.

- [29 — Startup and the request lifecycle](part-7-django/29-startup-and-the-request-lifecycle.md)
- [30 — Models, metaclasses, and migrations](part-7-django/30-models-metaclasses-and-migrations.md)
- [31 — QuerySets, SQL, and performance](part-7-django/31-querysets-sql-and-performance.md)
- [32 — Transactions and concurrent writes](part-7-django/32-transactions-and-concurrent-writes.md)
- [33 — Templates, forms, sessions, and permissions](part-7-django/33-templates-forms-sessions-and-permissions.md)
- [34 — Testing, caching, and the sync/async boundary](part-7-django/34-testing-caching-and-the-sync-async-boundary.md)

## Part 8 — Diagnose and operate both applications

Run and diagnose both applications, then compare the same write.

- [35 — Production processes and configuration](part-8-operations/35-production-processes-and-configuration.md)
- [36 — Logs, metrics, and request traces](part-8-operations/36-logs-metrics-and-request-traces.md)
- [37 — Load, timeouts, and recovery](part-8-operations/37-load-timeouts-and-recovery.md)
- [38 — Profile and fix a Python bottleneck](part-8-operations/38-profile-and-fix-a-python-bottleneck.md)
- [39 — Deploy and verify](part-8-operations/39-deploy-and-verify.md)
- [40 — Final comparison](part-8-operations/40-final-comparison.md)
