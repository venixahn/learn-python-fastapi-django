import asyncio
from collections import deque
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from book_app import create_app
from books import BookRepository, create_schema, open_database


DUNE = {"isbn": "978-0441172719", "title": "Dune", "author": "Frank Herbert"}


async def request(app, method, events, path="/books", content_type=b"application/json"):
    incoming = deque(events)
    outgoing = []

    async def receive():
        return incoming.popleft()

    async def send(event):
        outgoing.append(event)

    await app(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [(b"content-type", content_type)],
        },
        receive,
        send,
    )
    return outgoing


def body_event(body, more=False):
    return {"type": "http.request", "body": body, "more_body": more}


async def check_response(app, method, events, status, expected, **request_options):
    start, finish = await request(app, method, events, **request_options)
    assert start["type"] == "http.response.start"
    assert start["status"] == status
    headers = dict(start["headers"])
    assert headers[b"x-demo-layer"] == b"trace"
    assert headers[b"content-type"] == b"application/json"
    assert finish["type"] == "http.response.body"
    assert not finish.get("more_body", False)
    assert int(headers[b"content-length"]) == len(finish["body"])
    decoded = json.loads(finish["body"])
    assert decoded == expected
    print(f"body: {decoded}")
    return headers


def arrange_failure(path):
    with closing(open_database(path)) as connection, connection:
        connection.execute("""
            CREATE TRIGGER reject_demo_event
            BEFORE INSERT ON book_events
            WHEN NEW.isbn = 'rollback-case'
            BEGIN
                SELECT RAISE(ABORT, 'forced event failure');
            END
        """)


async def exercise(path):
    app = create_app(BookRepository(path))
    serialized = json.dumps(DUNE).encode("utf-8")
    await check_response(
        app, "POST", [body_event(serialized[:20], more=True), body_event(serialized[20:])],
        201, DUNE,
    )
    await check_response(app, "GET", [], 200, [DUNE])
    await check_response(
        app, "POST", [body_event(b"{")], 400, {"error": "invalid JSON"}
    )
    await check_response(
        app, "POST", [body_event(b'{"isbn": "   "}')], 422,
        {"error": "isbn must be a nonblank string"},
    )
    await check_response(
        app, "POST", [body_event(serialized)], 415, {"error": "expected application/json"},
        content_type=b"text/plain",
    )
    await check_response(
        app, "POST", [body_event(b" " * 4097)], 413, {"error": "request body too large"}
    )
    await check_response(
        app, "POST", [body_event(serialized)], 409, {"error": "isbn already exists"}
    )
    headers = await check_response(app, "DELETE", [], 405, {"error": "method not allowed"})
    assert headers[b"allow"] == b"GET, POST"
    await check_response(app, "GET", [], 404, {"error": "not found"}, path="/unknown")
    assert not await request(
        app, "POST", [body_event(b"{", more=True), {"type": "http.disconnect"}],
    )

    rollback_book = {**DUNE, "isbn": "rollback-case"}
    rollback_body = body_event(json.dumps(rollback_book).encode("utf-8"))
    await check_response(app, "POST", [rollback_body], 500, {"error": "database operation failed"})
    await check_response(app, "GET", [], 200, [DUNE])

    with closing(open_database(path)) as connection:
        events = connection.execute("SELECT isbn, action FROM book_events").fetchall()
    assert events == [(DUNE["isbn"], "created")]
    print("rollback verified: one committed book and one event")


def main():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "reading-list.sqlite3"
        create_schema(path)
        arrange_failure(path)
        asyncio.run(exercise(path))


if __name__ == "__main__":
    main()
