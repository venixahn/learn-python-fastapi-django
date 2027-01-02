import asyncio
from contextlib import contextmanager
from importlib import import_module
from inspect import signature
import sys

import httpx
from fastapi import FastAPI
from fastapi.dependencies import utils
from fastapi.routing import APIRoute, APIRouter, run_endpoint_function
from starlette.routing import Route, Router


@contextmanager
def record_calls(targets):
    observed = []
    names = {function.__code__: label for label, function in targets}
    previous = sys.getprofile()

    def profile(frame, event, arg):
        if event == "call" and frame.f_code in names:
            label = names[frame.f_code]
            if label not in observed:
                observed.append(label)

    sys.setprofile(profile)
    try:
        yield observed
    finally:
        sys.setprofile(previous)


def load_routes():
    targets = [
        ("FastAPI.get", FastAPI.get),
        ("APIRouter.add_api_route", APIRouter.add_api_route),
        ("APIRoute.__init__", APIRoute.__init__),
        ("get_dependant", utils.get_dependant),
        ("get_typed_signature", utils.get_typed_signature),
    ]
    with record_calls(targets) as observed:
        module = import_module("routes")
    print("import, first call per function:", " -> ".join(observed))

    for route in module.app.routes:
        if isinstance(route, APIRoute):
            print("registered:", route.path, signature(route.endpoint))
    book_route = next(
        route for route in module.app.routes
        if isinstance(route, APIRoute) and route.endpoint is module.get_book
    )
    print("route methods:", sorted(book_route.methods))
    return module


def log_asgi(app):
    async def wrapped(scope, receive, send):
        if scope["type"] == "http":
            print(f"ASGI scope: {scope['method']} {scope['path']} query={scope['query_string']!r}")

        async def logged_send(event):
            if event["type"] == "http.response.start":
                print("ASGI response status:", event["status"])
            await send(event)

        await app(scope, receive, logged_send)

    return wrapped


async def exercise(module):
    targets = [
        ("FastAPI.__call__", FastAPI.__call__),
        ("Router.app", Router.app),
        ("Route.matches", Route.matches),
        ("solve_dependencies", utils.solve_dependencies),
        ("run_endpoint_function", run_endpoint_function),
        ("get_book", module.get_book),
    ]
    transport = httpx.ASGITransport(app=log_asgi(module.app))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        with record_calls(targets) as observed:
            response = await client.get("/books/9780141439587?compact=true")
        print("request, first call per function:", " -> ".join(observed))
        print("book:", response.json())
        assert response.status_code == 200
        assert response.json() == {"isbn": "9780141439587", "compact": True}

        literal = await client.get("/books/stats")
        print("literal first:", literal.json())
        assert literal.json() == {"total": 1}

        with record_calls(targets) as observed:
            invalid = await client.get("/books/one?compact=maybe")
        print("bad query:", invalid.status_code, invalid.json()["detail"][0]["loc"])
        print("endpoint reached after invalid query:", "get_book" in observed)
        assert invalid.status_code == 422
        assert "get_book" not in observed

        wrong_method = await client.post("/books/one")
        print("wrong method:", wrong_method.status_code, wrong_method.headers["allow"])
        assert wrong_method.status_code == 405
        assert wrong_method.headers["allow"] == "GET"

    transport = httpx.ASGITransport(app=module.reversed_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        literal = await client.get("/books/stats")
        print("parameter first:", literal.json())
        assert literal.json() == {"isbn": "stats", "compact": False}


def main():
    module = load_routes()
    asyncio.run(exercise(module))


if __name__ == "__main__":
    main()
