# 39 — Deploy and verify

[Roadmap](../ROADMAP.md) · [Previous · 38 — Profile and fix a Python bottleneck](38-profile-and-fix-a-python-bottleneck.md) · [Next · 40 — Final comparison](40-final-comparison.md)

**Goal.** Start the existing FastAPI and Django applications as separate HTTP processes, initialize their data stores, and verify the same business read over the wire.

## Prepare persistent state before starting traffic

[The deployment lab](../../code/part-8-operations/39-deploy-and-verify/deploy_lab.py) uses separate SQLite files in a temporary deployment directory. Each file persists independently across connections and belongs to one application. This makes the process boundary visible and lets the output compare business behavior without sharing schemas.

| Step | FastAPI | Django |
| --- | --- | --- |
| Configure | Set the database path through `READING_API_DB`. A [small entry point](../../code/part-8-operations/39-deploy-and-verify/fastapi_entry.py) creates [lesson 26's app](../part-6-fastapi/26-auth-authorization-and-api-errors.md) and adds a liveness route. | Set `READING_SITE_DB`, generate a temporary `READING_SITE_SECRET`, restrict `READING_SITE_HOSTS` to loopback, and set `READING_SITE_DEBUG=0`. Use [lesson 33's ASGI entry point](../../code/part-7-django/33-templates-forms-sessions-and-permissions/reading_site/asgi.py). |
| Apply schema and seed | [Lesson 16's importer](../part-3-python-projects/16-testing-tooling-and-releases.md) creates the initial compatible table and imports one shared book. FastAPI's lifespan initializes its additional tables on startup. | Run `manage.py migrate --noinput` once before starting the server, then the lesson's fixture command for local users and the same shared book. |
| Serve | Run Uvicorn in a subprocess and enable ASGI lifespan. | Run Uvicorn in a second subprocess with lifespan disabled. Django's ASGI handler serves HTTP requests, and migrations have already run as a separate command. |

Separate schema changes from request serving. Running Django migrations before workers start makes it clear which schema the code expects, and it avoids turning migration work into a startup race between workers. The FastAPI example uses its existing small schema initializer instead of a migration tool. For a managed database, coordinate schema changes, connection limits, and worker rollouts as distinct operations. [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [FastAPI worker processes](https://fastapi.tiangolo.com/deployment/server-workers/)

## Check liveness and a real read

Both Uvicorn processes bind to ephemeral ports on `127.0.0.1`. The supervisor waits for each startup log and then sends requests to the assigned address. It issues the same `GET /health/` liveness check to both processes. The authenticated list read then proves that routing, identity, and database access work together. The API uses the fixture bearer token and returns JSON. The browser client logs in using Django's form, retains the session cookie, and checks the rendered list for the same record.

When a check fails, inspect startup output first to find configuration or bind errors. If health succeeds and the read fails, inspect the database schema, credentials, and the application's request logs. A liveness route can stay healthy while persistence or authentication is broken.

The lab reproduces a deployment on a single machine. Its fixture credentials and development-oriented SQLite stores are local. For a public deployment, supply a real identity system and secrets through the deployment environment, terminate TLS, configure trusted hosts and HTTPS protections, and serve collected Django static assets through the chosen web layer. Use a production configuration with `manage.py check --deploy`. The local HTTP smoke run exercises application readiness through a real read.

Follow the [shared environment setup](../ROADMAP.md#part-7--django-in-depth), then run from the repository root. The launcher owns both child processes and removes their temporary data after they stop.

```sh
python code/part-8-operations/39-deploy-and-verify/deploy_lab.py
```

```text
Django migration applied: library.0001_initial
Separate SQLite files seeded with the same shared record.
FastAPI GET /health/: 200 {'status': 'ok'}
Django GET /health/: 200 {'status': 'ok'}
FastAPI authenticated read: 200 The Odyssey
Django authenticated read: 200 The Odyssey
Both HTTP processes stopped.
```

## Recap

- Supply configuration and apply persistent schema changes before accepting traffic.
- Probe both liveness and an authenticated operation that uses storage.
- Supervise startup and shutdown explicitly so the verification has a repeatable process boundary.
