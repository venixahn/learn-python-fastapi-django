# 36 — Logs, metrics, and request traces

[Roadmap](../ROADMAP.md) · [Previous · 35 — Production processes and configuration](35-production-processes-and-configuration.md) · [Next · 37 — Load, timeouts, and recovery](37-load-timeouts-and-recovery.md)

**Goal.** Follow one request through application middleware and SQLite, and use query counts and timings to locate the deliberately slow boundary.

A request takes 46 ms. Did it spend that time waiting for the database or assembling the response? Start by deciding which events to measure and which identifier will join them.

## Give related events a common identifier

[trace_request.py](../../code/part-8-operations/36-logs-metrics-and-request-traces/trace_request.py) instruments the real [Django list view](../part-7-django/33-templates-forms-sessions-and-permissions.md) and [FastAPI list route](../part-6-fastapi/26-auth-authorization-and-api-errors.md). Its two fixed request IDs make the transcript easy to follow. Each response also carries its ID as a header. A live service would generate a fresh identifier for each request, carry it through trusted service boundaries, and avoid using it as a metrics label because each ID would create a new series.

The logger emits request start, SQL boundary, and response events. The experiment records elapsed time with a monotonic clock. It logs a broad SQL resource class instead of statement values, cookies, credentials, or record titles. A separate metrics sink could aggregate the same completed events by route template and status into a request counter and latency histogram.

## Trace different execution paths

| Application | How the probe attaches |
| --- | --- |
| Django | Synchronous middleware wraps the request's database context using `connection.execute_wrapper`. The captured selects include session and user resolution plus the book query that runs while rendering. |
| FastAPI | ASGI middleware sets a context-local trace. The test supplies a measured SQLite connection through the repository. The sync route runs in an AnyIO worker, and the context is available there. In this fixture the bearer dependency needs no database lookup. |

Both probes add a short sleep **inside** the measured book query's execute boundary. This makes the signature visible without a database whose latency varies with dataset size. SQL duration here measures the execute calls and the injected wait. Fetching rows and constructing objects can add time outside that boundary. Request duration measures Django returning the response or FastAPI emitting the response-start event. Network transfer and streamed body duration have their own lifetimes. [Django database instrumentation](https://docs.djangoproject.com/en/5.2/topics/db/instrumentation/) · [AnyIO context propagation](https://anyio.readthedocs.io/en/stable/threads.html#context-propagation)

## Read one trace as a timeline

On Django's path, the wrapper is attached around response generation:

```python
with connection.execute_wrapper(execute):
    response = self.get_response(request)
```

The request starts before any captured query. Session and user queries appear when authentication is resolved. The books query runs inside the same response path. The probe injects about 30 ms at that execution boundary, then logs the final response. The same request ID on each line and in the response header ties these events together.

**Change the identity mechanism.** FastAPI's bearer fixture is a dictionary lookup, so the matching trace contains a single books query. Its SQL wrapper gets the current trace from a `ContextVar`, which AnyIO propagates to the synchronous worker. The smaller query count reflects the different request path. It does not establish a general performance ranking.

**Change the shape of the delay.** One slow query and twenty fast queries can produce similar totals. The first pattern directs you to a statement, its plan, and locks. The second directs you to repeated access, such as a relation lookup inside a template loop. When SQL explains only a small share of the request duration, extend the trace to queueing, rendering, or downstream I/O.

## Compare the traces

Follow the [Part 7 setup](../part-7-django/29-startup-and-the-request-lifecycle.md#setup), then run the probe against temporary databases. The durations below are from one run. Look at the query count and the share of time near the deliberately slow call.

```sh
python code/part-8-operations/36-logs-metrics-and-request-traces/trace_request.py
```

```text
request_id=django-demo event=request.start path=/books/
request_id=django-demo event=sql resource=session/auth elapsed_ms=0.1
request_id=django-demo event=sql resource=session/auth elapsed_ms=0.1
request_id=django-demo event=sql resource=books elapsed_ms=30.3
request_id=django-demo event=request.end status=200 queries=3 sql_ms=30.5 total_ms=46.6
request_id=fastapi-demo event=request.start path=/books
request_id=fastapi-demo event=sql resource=books elapsed_ms=30.3
request_id=fastapi-demo event=request.end status=200 queries=1 sql_ms=30.3 total_ms=32.2
```

The induced delay appears as one expensive book query, while the session and user selects are small. A different trace with many quick repeated queries would point toward a query-count problem. A trace where most time falls outside SQL would call for inspecting waiting, middleware, rendering, or response generation. These two paths use different response formats and authentication mechanisms, so compare each trace to its own expected behavior.

## Check your understanding

Two requests both show `total_ms=100`. The first reports twenty selects totaling 80 ms. The second reports one select taking 3 ms. What would you measure next?

<details>
<summary>Answer</summary>

For the first, group queries by shape and find the repeated call sites. For the second, instrument the unaccounted-for part of the request, such as waiting for a worker or rendering. The SQL execute boundary measures neither of those.

</details>

## Recap

- Use request identifiers to join individual logs and bounded labels to aggregate metrics.
- Record which boundary each measurement covers and account for the time outside it.
- Use both query counts and durations to decide whether to investigate repeated work, a slow query, or another layer.
