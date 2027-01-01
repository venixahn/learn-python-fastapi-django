import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from reading_api import create_app
from reading_storage import ReadingRepository


ALICE = {"Authorization": "Bearer fixture-alice"}
BOB = {"Authorization": "Bearer fixture-bob"}
PUBLIC = {"isbn": "imported", "title": "The Odyssey", "author": "Homer"}
PRIVATE = {"isbn": "collection/1", "title": "Dune", "author": "Frank Herbert"}


def report(label, response, expected_status, expected_code=None):
    assert response.status_code == expected_status, response.text
    data = response.json()
    if expected_code is not None:
        assert set(data) == {"error"}
        assert data["error"]["code"] == expected_code, data
        print(f"{label}: {response.status_code} {data['error']['code']}")
    else:
        print(f"{label}: {response.status_code} {data}")
    return data


def exercise(path: Path) -> None:
    ReadingRepository(path).initialize()
    with closing(sqlite3.connect(path, autocommit=False)) as connection, connection:
        connection.execute(
            "INSERT INTO books (isbn, title, author) VALUES (:isbn, :title, :author)", PUBLIC,
        )

    with TestClient(create_app(path)) as client:
        response = client.get("/books")
        report("missing identity", response, 401, "authentication_required")
        assert response.headers["www-authenticate"] == "Bearer"
        report("unknown token", client.get("/books", headers={"Authorization": "Bearer unknown"}),
               401, "authentication_required")

        report("malformed anonymous", client.post("/books", content="{", headers={
            "Content-Type": "application/json",
        }), 422, "invalid_request")
        report("invalid shape anonymous", client.post("/books", json={}),
               401, "authentication_required")
        invalid = report("invalid shape as Alice", client.post("/books", headers=ALICE, json={}),
                         422, "invalid_request")
        assert invalid["error"]["details"] == [
            {"location": ["body", field], "type": "missing"} for field in PRIVATE
        ]

        created = report("Alice creates", client.post("/books", headers=ALICE, json=PRIVATE), 201)
        assert created == PRIVATE
        alice_book = report(
            "Alice detail",
            client.get("/book", headers=ALICE, params={"isbn": PRIVATE["isbn"]}), 200,
        )
        assert alice_book == PRIVATE
        hidden = report(
            "Bob requests Alice's book",
            client.get("/book", headers=BOB, params={"isbn": PRIVATE["isbn"]}), 404, "book_not_found",
        )
        missing = report(
            "Bob requests missing book",
            client.get("/book", headers=BOB, params={"isbn": "missing"}), 404, "book_not_found",
        )
        assert hidden == missing
        assert report("Alice list", client.get("/books", headers=ALICE), 200) == [PRIVATE, PUBLIC]
        assert report("Bob list", client.get("/books", headers=BOB), 200) == [PUBLIC]
        assert report(
            "Bob reads imported book",
            client.get("/book", headers=BOB, params={"isbn": PUBLIC["isbn"]}), 200,
        ) == PUBLIC
        owner_conflict = report("Alice repeats ISBN", client.post("/books", headers=ALICE, json=PRIVATE),
                                409, "isbn_conflict")
        other_conflict = report("Bob tries same ISBN", client.post("/books", headers=BOB, json=PRIVATE),
                                409, "isbn_conflict")
        assert owner_conflict == other_conflict
        report("unregistered route", client.get("/unknown"), 404, "http_error")

        schema = client.get("/openapi.json").json()
        operation = schema["paths"]["/books"]["post"]
        assert operation["security"] == [{"HTTPBearer": []}]
        response_schema = operation["responses"]["422"]["content"]["application/json"]["schema"]
        assert response_schema["$ref"] == "#/components/schemas/ErrorResponse"
        print("OpenAPI: HTTPBearer and ErrorResponse for POST validation errors")

    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("SELECT isbn, actor FROM book_owners").fetchall() == [
            (PRIVATE["isbn"], "alice"),
        ]
        assert connection.execute("SELECT isbn, action FROM book_events").fetchall() == [
            (PRIVATE["isbn"], "created"),
        ]
    print("database: one committed ownership row and audit event")


def main() -> None:
    with TemporaryDirectory() as folder:
        exercise(Path(folder) / "reading.sqlite3")


if __name__ == "__main__":
    main()
