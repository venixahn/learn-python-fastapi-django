import asyncio
from dataclasses import asdict
import json
import sqlite3

from books import Book, DuplicateBook


MAX_BODY_BYTES = 4096
BOOK_FIELDS = ("isbn", "title", "author")


class HttpError(Exception):
    def __init__(self, status, message, headers=()):
        super().__init__(message)
        self.status = status
        self.headers = headers


class ClientDisconnected(Exception):
    pass


def reject_non_json_number(token):
    raise ValueError(f"unexpected JSON constant: {token}")


async def read_json(scope, receive):
    media_type = next(
        (value.split(b";", 1)[0].strip().lower()
         for name, value in scope["headers"] if name.lower() == b"content-type"),
        b"",
    )
    if media_type != b"application/json":
        raise HttpError(415, "expected application/json")

    body = bytearray()
    while True:
        event = await receive()
        if event["type"] == "http.disconnect":
            raise ClientDisconnected
        chunk = event.get("body", b"")
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            raise HttpError(413, "request body too large")
        body.extend(chunk)
        if not event.get("more_body", False):
            break

    try:
        return json.loads(body.decode("utf-8"), parse_constant=reject_non_json_number)
    except (ValueError, RecursionError):
        raise HttpError(400, "invalid JSON") from None


def validate_book(value):
    if not isinstance(value, dict):
        raise HttpError(422, "expected a JSON object")
    fields = {}
    for name in BOOK_FIELDS:
        field = value.get(name)
        if not isinstance(field, str) or not field.strip():
            raise HttpError(422, f"{name} must be a nonblank string")
        try:
            field.encode("utf-8")
        except UnicodeEncodeError:
            raise HttpError(422, f"{name} must contain valid Unicode") from None
        fields[name] = field
    return Book(**fields)


async def send_json(send, status, data, extra_headers=()):
    # ASCII escapes also keep JSON safe to serialize when decoding escaped Unicode.
    body = json.dumps(data).encode("utf-8")
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
        *extra_headers,
    ]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


def trace_middleware(app, trace):
    async def wrapped(scope, receive, send):
        trace(f"in {scope['method']} {scope['path']}")

        async def tagged_send(event):
            if event["type"] == "http.response.start":
                trace(f"out {event['status']}")
                event = {**event, "headers": [*event["headers"], (b"x-demo-layer", b"trace")]}
            await send(event)

        await app(scope, receive, tagged_send)

    return wrapped


def create_app(repository, trace=print):
    async def get_books(scope, receive):
        books = await asyncio.to_thread(repository.list)
        return 200, [asdict(book) for book in books]

    async def post_book(scope, receive):
        book = validate_book(await read_json(scope, receive))
        await asyncio.to_thread(repository.add, book)
        return 201, asdict(book)

    routes = {"/books": {"GET": get_books, "POST": post_book}}

    async def dispatch(scope, receive, send):
        methods = routes.get(scope["path"])
        try:
            if methods is None:
                raise HttpError(404, "not found")
            handler = methods.get(scope["method"])
            if handler is None:
                allowed = ", ".join(methods).encode("ascii")
                raise HttpError(405, "method not allowed", [(b"allow", allowed)])
            status, data = await handler(scope, receive)
        except ClientDisconnected:
            return
        except HttpError as error:
            await send_json(send, error.status, {"error": str(error)}, error.headers)
        except DuplicateBook:
            await send_json(send, 409, {"error": "isbn already exists"})
        except sqlite3.Error:
            await send_json(send, 500, {"error": "database operation failed"})
        else:
            await send_json(send, status, data)

    application = trace_middleware(dispatch, trace)

    async def http_app(scope, receive, send):
        if scope["type"] != "http":
            raise RuntimeError("this example handles HTTP scopes")
        await application(scope, receive, send)

    return http_app
