import asyncio
import os
from wsgiref.util import setup_testing_defaults

import httpx
from django.apps import apps
from django.core.asgi import get_asgi_application
from django.core.wsgi import get_wsgi_application

from reading_lab.trace import events


def wsgi_request(application):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO="/books/fixture-1/", HTTP_HOST="testserver")

    def start_response(status, headers, exc_info=None):
        trace_header = dict(headers)["X-Reading-Lab"]
        events.append(f"WSGI response: {status}, trace={trace_header}")

    result = application(environ, start_response)
    try:
        assert b"".join(result) == b'{"isbn": "fixture-1"}'
    finally:
        result.close()


async def asgi_request(application):
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/books/fixture-1/")
    assert response.json() == {"isbn": "fixture-1"}
    events.append(f"ASGI response: {response.status_code}, trace={response.headers['X-Reading-Lab']}")


def main():
    os.environ["DJANGO_SETTINGS_MODULE"] = "reading_lab.settings"
    wsgi = get_wsgi_application()
    events.append(f"WSGI app: {type(wsgi).__name__}, registry ready={apps.ready}")
    wsgi_request(wsgi)
    asgi = get_asgi_application()
    events.append(f"ASGI app: {type(asgi).__name__}, registry ready={apps.ready}")
    asyncio.run(asgi_request(asgi))
    assert sum(event.startswith("registry: ready()") for event in events) == 1
    print(*events, sep="\n")


if __name__ == "__main__":
    main()
