import logging
import os
import sqlite3
import sys
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection, connections
from django.test import Client, override_settings
from fastapi.testclient import TestClient


CODE = Path(__file__).resolve().parents[2]
DJANGO_PROJECT = CODE / "part-7-django" / "33-templates-forms-sessions-and-permissions"
FASTAPI_LESSON = CODE / "part-6-fastapi" / "26-auth-authorization-and-api-errors"
LOGGER = logging.getLogger("reading_trace")
REQUEST_TRACE = ContextVar("request_trace", default=None)


@dataclass
class Trace:
    request_id: str
    path: str
    start: float = field(default_factory=perf_counter)
    operations: list[tuple[str, float]] = field(default_factory=list)

    def begin(self):
        LOGGER.info("request_id=%s event=request.start path=%s", self.request_id, self.path)

    def measure_sql(self, sql, operation):
        if not sql.lstrip().upper().startswith("SELECT"):
            return operation()
        resource = "books" if "books" in sql or "library_book" in sql else "session/auth"
        start = perf_counter()
        try:
            if resource == "books":
                # Place the deliberate delay at the database-call boundary.
                sleep(0.03)
            return operation()
        finally:
            duration = (perf_counter() - start) * 1000
            self.operations.append((resource, duration))
            LOGGER.info(
                "request_id=%s event=sql resource=%s elapsed_ms=%.1f",
                self.request_id, resource, duration,
            )

    def finish(self, status):
        elapsed = (perf_counter() - self.start) * 1000
        total_sql = sum(duration for _, duration in self.operations)
        counts = [name for name, _ in self.operations]
        LOGGER.info(
            "request_id=%s event=request.end status=%d queries=%d sql_ms=%.1f total_ms=%.1f",
            self.request_id, status, len(counts), total_sql, elapsed,
        )
        assert counts.count("books") == 1 and total_sql >= 30 and elapsed >= total_sql


class DjangoTraceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        trace = Trace("django-demo", request.path)
        trace.begin()

        def execute(measure, sql, params, many, context):
            return trace.measure_sql(sql, lambda: measure(sql, params, many, context))

        with connection.execute_wrapper(execute):
            response = self.get_response(request)
        trace.finish(response.status_code)
        response["X-Request-ID"] = trace.request_id
        return response


class FastAPITrace:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        trace = Trace("fastapi-demo", scope["path"])
        trace.begin()
        token = REQUEST_TRACE.set(trace)

        async def send_measured(message):
            if message["type"] == "http.response.start":
                trace.finish(message["status"])
                headers = [*message["headers"], (b"x-request-id", trace.request_id.encode("ascii"))]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_measured)
        finally:
            REQUEST_TRACE.reset(token)


class MeasuredConnection(sqlite3.Connection):
    def execute(self, sql, parameters=()):
        trace = REQUEST_TRACE.get()
        if trace is None:
            return super().execute(sql, parameters)
        execute = super().execute
        return trace.measure_sql(sql, lambda: execute(sql, parameters))


def django_trace(database):
    sys.path.insert(0, str(DJANGO_PROJECT))
    os.environ["READING_SITE_DB"] = str(database)
    os.environ["READING_SITE_HOSTS"] = "testserver"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "reading_site.settings")
    django.setup()
    call_command("migrate", interactive=False, verbosity=0)

    from django.contrib.auth import get_user_model
    from library.models import Book

    alice = get_user_model().objects.create_user(username="alice")
    Book.objects.create(isbn="shared", title="The Odyssey", author="Homer")
    with override_settings(MIDDLEWARE=["__main__.DjangoTraceMiddleware", *settings.MIDDLEWARE]):
        client = Client()
        client.force_login(alice)
        response = client.get("/books/")
    assert response.status_code == 200 and response["X-Request-ID"] == "django-demo"
    assert b"The Odyssey" in response.content


def fastapi_trace(database):
    sys.path.insert(0, str(FASTAPI_LESSON))
    from reading_api import create_app
    from reading_storage import ReadingRepository

    class TracedRepository(ReadingRepository):
        def _connect(self):
            db = sqlite3.connect(self.path, autocommit=True, factory=MeasuredConnection)
            db.execute("PRAGMA foreign_keys = ON")
            db.row_factory = sqlite3.Row
            db.autocommit = False
            return db

    app = create_app(database)
    with TestClient(FastAPITrace(app)) as client:
        repository = TracedRepository(database)
        repository.add({"isbn": "sample", "title": "The Odyssey", "author": "Homer"}, "alice")
        app.state.repository = repository
        response = client.get("/books", headers={"Authorization": "Bearer fixture-alice"})
    assert response.status_code == 200 and response.headers["X-Request-ID"] == "fastapi-demo"
    assert response.json()[0]["title"] == "The Odyssey"


def main():
    logging.basicConfig(level=logging.WARNING, stream=sys.stdout, format="%(message)s")
    LOGGER.setLevel(logging.INFO)
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        try:
            django_trace(folder / "django.sqlite3")
        finally:
            connections.close_all()
        fastapi_trace(folder / "fastapi.sqlite3")


if __name__ == "__main__":
    main()
