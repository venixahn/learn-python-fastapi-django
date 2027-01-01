import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send


class Book(BaseModel):
    isbn: str
    title: str
    author: str


def open_database(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path, autocommit=False)


def initialize(path: Path) -> None:
    with closing(open_database(path)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS books (
                isbn TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS book_events (isbn TEXT NOT NULL, action TEXT NOT NULL)
        """)


def write_book(path: Path, book: Book, trace: list[str]) -> None:
    with closing(open_database(path)) as connection:
        try:
            with connection:
                connection.execute(
                    "INSERT INTO books (isbn, title, author) VALUES (?, ?, ?)",
                    (book.isbn, book.title, book.author),
                )
                trace.append("db: inserted book")
                connection.execute(
                    "INSERT INTO book_events (isbn, action) VALUES (?, ?)",
                    (book.isbn, "created"),
                )
        except sqlite3.Error:
            trace.append("db: rolled back")
            raise
        trace.append("db: committed")


class TraceResponses:
    def __init__(self, app: ASGIApp, trace: list[str]) -> None:
        self.app = app
        self.trace = trace

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def traced_send(event):
            if event["type"] == "http.response.start":
                self.trace.append(f"send: status {event['status']}")
            if event["type"] == "http.response.body" and not event.get("more_body"):
                self.trace.append("send: final body")
            await send(event)

        await self.app(scope, receive, traced_send)


def create_app(path: Path, trace: list[str]) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await run_in_threadpool(initialize, path)
        app.state.database_path = path
        trace.append("lifespan: started")
        try:
            yield
        finally:
            trace.append("lifespan: stopped")

    app = FastAPI(lifespan=lifespan)
    app.add_middleware(TraceResponses, trace=trace)

    async def request_resource(request: Request):
        resource = {"path": request.app.state.database_path}
        trace.append("request dependency: enter")
        try:
            yield resource
        finally:
            trace.append("request dependency: exit")

    async def writer(resource: Annotated[dict, Depends(request_resource)]):
        trace.append("function dependency: enter")
        try:
            yield resource
        finally:
            trace.append("function dependency: exit")

    @app.post("/books", status_code=201)
    async def add_book(
        book: Book,
        request_resource_value: Annotated[dict, Depends(request_resource)],
        writer_resource_value: Annotated[dict, Depends(writer, scope="function")],
    ) -> Book:
        trace.append(f"endpoint: same cached resource {request_resource_value is writer_resource_value}")
        try:
            await run_in_threadpool(write_book, writer_resource_value["path"], book, trace)
        except sqlite3.Error as error:
            raise HTTPException(500, "database operation failed") from error
        return book

    return app


def exercise(path: Path) -> list[str]:
    trace: list[str] = []
    with TestClient(create_app(path, trace)) as client:
        with closing(open_database(path)) as connection, connection:
            connection.execute("""
                CREATE TRIGGER reject_demo_event
                BEFORE INSERT ON book_events WHEN NEW.isbn = 'rollback-case'
                BEGIN SELECT RAISE(ABORT, 'forced event failure'); END
            """)
        book = {"isbn": "first", "title": "Dune", "author": "Frank Herbert"}
        success = client.post("/books", json=book)
        failure = client.post("/books", json={**book, "isbn": "rollback-case"})
        assert success.status_code == 201 and success.json() == book
        assert failure.status_code == 500
        assert trace.count("request dependency: enter") == 2
        assert trace.count("endpoint: same cached resource True") == 2
        assert trace.index("db: committed") < trace.index("function dependency: exit")
        assert trace.index("function dependency: exit") < trace.index("send: status 201")
        assert trace.index("send: final body") < trace.index("request dependency: exit")
        with closing(open_database(path)) as reader:
            books = reader.execute("SELECT isbn FROM books ORDER BY isbn").fetchall()
            audit = reader.execute("SELECT isbn, action FROM book_events").fetchall()
        assert books == [("first",)]
        assert audit == [("first", "created")]
        trace.append("fresh reader: one committed book and audit event")
    return trace


def main() -> None:
    with TemporaryDirectory() as folder:
        print(*exercise(Path(folder) / "reading.sqlite3"), sep="\n")


if __name__ == "__main__":
    main()
