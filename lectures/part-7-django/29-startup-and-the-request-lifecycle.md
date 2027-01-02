# 29 — Startup and the request lifecycle

[Roadmap](../ROADMAP.md) · [Previous · 28 — API tests and production behavior](../part-6-fastapi/28-api-tests-and-production-behavior.md) · [Next · 30 — Models, metaclasses, and migrations](30-models-metaclasses-and-migrations.md)

**Goal.** Trace Django setup and locate the point where either gateway hands a request to the middleware and view.

[Lesson 21](../part-5-web-foundations/21-http-from-the-wire-to-a-callable.md) showed the server contracts. Here their entry points build Django handlers. A WSGI server supplies an environment and `start_response`. An ASGI server supplies a scope and message callables. Django translates each into an `HttpRequest` subclass and runs the configured application.

## Settings lead to a populated registry

The probe selects [settings.py](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/settings.py) with `DJANGO_SETTINGS_MODULE`. Django's lazy settings object loads that module upon access. Both gateway factories call `django.setup()`, which configures logging and populates the application registry from `INSTALLED_APPS`. The registry imports or creates the listed app configs, imports their models, then calls each `AppConfig.ready()`. [Django settings](https://docs.djangoproject.com/en/5.2/topics/settings/) · [Application initialization](https://docs.djangoproject.com/en/5.2/ref/applications/#initialization-process)

An app config can be available while its models are still loading. A `ready()` hook can obtain its models before the whole registry marks its final `ready` flag. [CatalogConfig](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/apps.py) records both facts. Keep database access out of `ready()` so setup also works before migrations and during management commands. Creating both gateway handlers in this experiment reuses the same populated registry. A separate server process has its own.

## Middleware wraps resolution and the view

Each handler constructs its middleware chain from settings. The outer layers see the incoming request before URL resolution. Django resolves the path in its URL configuration, stores the match in `request.resolver_match`, and invokes the view with the captured path arguments. The response unwinds through the middleware chain. The [middleware](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/middleware.py) reads the resolved name on that return path and adds a response header. The [URL configuration and view](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/urls.py) show the delimiter around the ISBN and the name used by the resolver. [Middleware order](https://docs.djangoproject.com/en/5.2/topics/http/middleware/#middleware-order-and-layering) · [URL resolution](https://docs.djangoproject.com/en/5.2/topics/http/urls/#how-django-processes-a-request)

```mermaid
flowchart LR
    W["WSGI environ"] --> R["Django request"]
    A["ASGI scope and events"] --> R
    R --> M["Middleware enters"]
    M --> U["URL resolver"]
    U --> V["View"]
    V --> O["Response through middleware"]
```

The WSGI caller directly invokes the WSGI handler. HTTPX drives the ASGI handler with messages in the same process. The ASGI handler adapts this synchronous middleware and view as needed. Lesson 34 measures a sync/async boundary explicitly. For the pinned source, see [WSGIHandler](https://github.com/django/django/blob/5.2.20/django/core/handlers/wsgi.py), [ASGIHandler](https://github.com/django/django/blob/5.2.20/django/core/handlers/asgi.py), and the common [BaseHandler](https://github.com/django/django/blob/5.2.20/django/core/handlers/base.py).

## Worked experiment · Two handlers and one registry

Follow the [Part 7 setup](../ROADMAP.md#part-7--django-in-depth). Run [trace_django.py](../../code/part-7-django/29-startup-and-the-request-lifecycle/trace_django.py) from the repository root.

```sh
python code/part-7-django/29-startup-and-the-request-lifecycle/trace_django.py
```

```text
settings: module loaded
models: imported with apps_ready=True, models_ready=False
registry: ready() sees catalog.Book; global ready=False
WSGI app: WSGIHandler, registry ready=True
middleware in: WSGIRequest /books/fixture-1/
urls: building URL patterns
view: book-detail, ISBN=fixture-1
middleware out: book-detail, 200
WSGI response: 200 OK, trace=traced
ASGI app: ASGIHandler, registry ready=True
middleware in: ASGIRequest /books/fixture-1/
view: book-detail, ISBN=fixture-1
middleware out: book-detail, 200
ASGI response: 200, trace=traced
```

Here the URL configuration is first loaded during resolution in the first request. The two requests reach the same view, with distinct gateway request classes and response representations.

## Recap

- Find the settings module and inspect `INSTALLED_APPS` to understand what Django loads at startup.
- Locate the middleware layer relative to URL resolution and view execution.
- Identify the server boundary before interpreting WSGI and ASGI traces.
