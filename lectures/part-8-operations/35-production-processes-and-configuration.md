# 35 — Production processes and configuration

[Roadmap](../ROADMAP.md) · [Previous · 34 — Testing, caching, and the sync/async boundary](../part-7-django/34-testing-caching-and-the-sync-async-boundary.md) · [Next · 36 — Logs, metrics, and request traces](36-logs-metrics-and-request-traces.md)

**Goal.** Observe two Uvicorn worker processes serving the same app and distinguish server shutdown, application lifespan, and database resource limits.

Two health requests return the same JSON. How would you prove that they came from different worker processes? Give the responses a piece of process-local evidence, then compare it with the supervisor's logs.

## Give each boundary an owner

The [worker factories](../../code/part-8-operations/35-production-processes-and-configuration/worker_apps.py) start the [Django browser site](../part-7-django/33-templates-forms-sessions-and-permissions.md) and [FastAPI reading-list app](../part-6-fastapi/26-auth-authorization-and-api-errors.md) through their real ASGI callables. The FastAPI factory adds a process health route. An ASGI wrapper adds the worker PID to response headers for observation. The health routes are liveness checks, since they return without a database query. A database-dependent readiness check would have a different purpose.

The probe passes the environment explicitly to each server process. Django receives a fresh secret and a database path, sets `DEBUG=False`, and allows only the local target host. This loopback rehearsal uses the course settings. A public service would need appropriate TLS and cookie settings, a real identity provider for the API, and external secret management. [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)

| Boundary | Observed behavior |
| --- | --- |
| Socket and concurrency admission | Uvicorn binds one loopback listener per service. The supervising process starts two workers that can accept from that listener. |
| Application lifespan | FastAPI's lifespan hook completes in both workers. The Django HTTP callable is launched with lifespan handling disabled. |
| Schema changes | The probe runs Django migrations before workers start. The FastAPI lifespan runs an idempotent schema initialization for this fixture. In deployment, coordinate schema migrations as a separate step before starting replicas. |
| Database resource limits | Each worker has its own execution state and database access. SQLite file locks are shared across processes, so adding workers does not remove the one-writer constraint. |

A process count, a server concurrency setting, a worker-thread limit, and a database connection limit are separate controls. The lab sets `--workers 2` and `--limit-concurrency 32`, then targets health checks with a small batch of short connections. A database using connection pools can see one pool budget per process, a multiplier that matters when sizing server and database capacity. Django keeps persistent connections disabled here, consistent with its ASGI guidance. [FastAPI workers](https://fastapi.tiangolo.com/deployment/server-workers/) · [Uvicorn settings](https://uvicorn.dev/settings/) · [Django persistent connections](https://docs.djangoproject.com/en/5.2/ref/databases/#persistent-connections)

## Read the evidence at each boundary

The ASGI wrapper adds a header while the app sends `http.response.start`:

```python
headers = [*message["headers"], (b"x-lab-pid", str(os.getpid()).encode("ascii"))]
message = {**message, "headers": headers}
```

Follow one request: the supervisor owns the listener, a worker accepts the connection, the app produces a response, and the wrapper adds the current worker's PID. The client opens fresh short-lived connections and collects distinct PIDs. Two distinct values establish that two workers served traffic. The supervisor log then supplies separate evidence that both started and stopped.

**Change the startup protocol.** With lifespan enabled, each FastAPI worker acknowledges application startup and shutdown. Django still has two worker starts and stops with lifespan disabled. Process lifecycle and ASGI lifespan are separate events. The migration command in the Django run modifies the database before the HTTP workers can accept any traffic.

**Change the health check.** Both applications can return 200 from a route that builds a small constant response. That response tells you a worker can answer HTTP. A query to the reading-list route also needs usable credentials and schema. Keep those checks separate when diagnosing a process that has started but cannot serve business reads.

## See who served the requests

Follow the [Part 7 setup](../part-7-django/29-startup-and-the-request-lifecycle.md#setup) and run [check_workers.py](../../code/part-8-operations/35-production-processes-and-configuration/check_workers.py). The probe uses Uvicorn worker supervision and POSIX SIGINT for orderly shutdown. It starts the two services in turn on OS-selected loopback ports, uses the PID headers to prove that two different processes served health responses, then checks startup and shutdown messages for both workers.

```sh
python code/part-8-operations/35-production-processes-and-configuration/check_workers.py
```

```text
Django: health 200 from 2 distinct worker processes
Django: 2 worker starts, 2 orderly stops
FastAPI: health 200 from 2 distinct worker processes
FastAPI: 2 worker starts, 2 orderly stops
FastAPI: application startup and shutdown acknowledged by both workers
```

## Check your understanding

You add a third worker to a service that opens a pool of up to four database connections per process. How many database connections could the service open, and does that establish how many writes can run at once?

<details>
<summary>Answer</summary>

The process-local budgets allow up to twelve pooled connections before any other clients are counted. The database still controls write concurrency. The SQLite example permits one writer at a time for the shared file, regardless of the number of serving processes.

</details>

## Recap

- Verify which processes serve requests and which setup runs once per worker.
- Treat schema changes, application setup, and health checks as separate operational steps.
- Check database constraints and total process-level connection budgets before increasing worker count.
