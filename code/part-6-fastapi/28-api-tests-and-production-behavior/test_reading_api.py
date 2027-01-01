import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


HERE = Path(__file__).resolve().parent
API_LESSON = HERE.parent / "26-auth-authorization-and-api-errors"
IMPORT_LESSON = (
    HERE.parents[1] / "part-3-python-projects" / "16-testing-tooling-and-releases"
)
# Resolve the earlier lessons' source explicitly, independent of the caller's directory.
sys.path[:0] = [str(API_LESSON), str(IMPORT_LESSON / "src")]
from reading_api import create_app, current_actor
from reading_list.importer import import_books


ALICE = {"Authorization": "Bearer fixture-alice"}
BOB = {"Authorization": "Bearer fixture-bob"}
BOOK = {"isbn": "example-isbn", "title": "Python Data Model", "author": "Example Author"}


@pytest.fixture
def database(tmp_path):
    return tmp_path / "reading.sqlite3"


@pytest.fixture
def api(database):
    app = create_app(database)
    with TestClient(app) as client:
        yield app, client


def database_contents(database):
    with closing(sqlite3.connect(database)) as connection:
        return {
            table: connection.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
            for table in ("books", "book_events", "book_owners")
        }


def test_imported_records_are_served(database):
    source = IMPORT_LESSON / "examples" / "books.jsonl"
    assert import_books(source, database) == 2
    with TestClient(create_app(database)) as client:
        response = client.get("/books", headers=ALICE)
    assert response.status_code == 200
    assert {item["title"] for item in response.json()} == {"The Odyssey", "Pride and Prejudice"}


def test_create_persists_and_respects_owner(api, database):
    _, client = api
    response = client.post("/books", headers=ALICE, json=BOOK)
    assert response.status_code == 201
    assert response.json() == BOOK
    print("Successful write:", response.status_code, response.json())
    books = database_contents(database)
    assert len(books["books"]) == len(books["book_events"]) == len(books["book_owners"]) == 1
    assert client.get("/book", headers=ALICE, params={"isbn": BOOK["isbn"]}).json() == BOOK
    assert client.get("/book", headers=BOB, params={"isbn": BOOK["isbn"]}).status_code == 404


def test_rejected_writes_leave_database_unchanged(api, database):
    _, client = api
    assert client.post("/books", headers=ALICE, json=BOOK).status_code == 201
    committed = database_contents(database)

    invalid = client.post("/books", headers=ALICE, json={**BOOK, "title": " "})
    assert invalid.status_code == 422
    assert "error" in invalid.json()
    assert database_contents(database) == committed

    duplicate = client.post("/books", headers=ALICE, json={**BOOK, "title": "Other title"})
    assert duplicate.status_code == 409
    assert "error" in duplicate.json()
    assert database_contents(database) == committed
    print("Rejected writes:", invalid.status_code, duplicate.status_code)


def test_dependency_override_is_scoped(api):
    app, client = api
    assert client.get("/books").status_code == 401
    app.dependency_overrides[current_actor] = lambda: "alice"
    try:
        response = client.get("/books")
        assert response.status_code == 200
        assert response.json() == []
    finally:
        app.dependency_overrides.pop(current_actor)
    assert client.get("/books").status_code == 401
