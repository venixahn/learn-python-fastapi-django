from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import httpx


DEPLOY_LESSON = Path(__file__).resolve().parent.parent / "39-deploy-and-verify"
sys.path.insert(0, str(DEPLOY_LESSON))
from deploy_lab import both_servers, form_token, login, prepare_state


BOOK = {"isbn": "private/fast-and-django", "title": "Python in practice", "author": "Example Author"}
ALICE = {"Authorization": "Bearer fixture-alice"}
BOB = {"Authorization": "Bearer fixture-bob"}
DETAIL = {"isbn": BOOK["isbn"]}


def fastapi_rows(database):
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            """
            SELECT books.isbn, books.title, books.author, book_owners.actor, book_events.action
              FROM books
              JOIN book_owners ON books.isbn = book_owners.isbn
              JOIN book_events ON books.isbn = book_events.isbn
             WHERE books.isbn = ?
            """,
            (BOOK["isbn"],),
        ).fetchall()


def django_rows(database):
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            """
            SELECT b.isbn, b.title, b.author, u.username, e.action
              FROM library_book AS b
              JOIN auth_user AS u ON b.owner_id = u.id
              JOIN library_bookevent AS e ON e.book_id = b.id
             WHERE b.isbn = ?
            """,
            (BOOK["isbn"],),
        ).fetchall()


def audit_table(database, *, misplaced):
    statement = (
        "ALTER TABLE book_events RENAME TO book_events_old"
        if misplaced else "ALTER TABLE book_events_old RENAME TO book_events"
    )
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(statement)


def verify_fastapi(base_url, database):
    with httpx.Client(base_url=base_url, timeout=4, trust_env=False) as api:
        audit_table(database, misplaced=True)
        try:
            failure = api.post("/books", headers=ALICE, json=BOOK)
            assert failure.status_code == 500 and failure.json()["error"]["code"] == "database_error"
            with closing(sqlite3.connect(database)) as connection:
                absent_table = connection.execute(
                    "SELECT name FROM sqlite_schema WHERE type = 'table' AND name = 'book_events'"
                ).fetchone()
                book = connection.execute("SELECT isbn FROM books WHERE isbn = ?", (BOOK["isbn"],)).fetchone()
                owner = connection.execute(
                    "SELECT actor FROM book_owners WHERE isbn = ?", (BOOK["isbn"],)
                ).fetchone()
            assert absent_table is None and book is None and owner is None
            print("FastAPI fault: 500, audit table missing, no partial book or owner")
        finally:
            audit_table(database, misplaced=False)

        success = api.post("/books", headers=ALICE, json=BOOK)
        assert success.status_code == 201 and success.json() == BOOK
        rows = fastapi_rows(database)
        assert rows == [(*BOOK.values(), "alice", "created")]
        print("FastAPI repaired: 201, book/owner/audit committed:", rows[0])
        hidden = api.get("/book", params=DETAIL, headers=BOB)
        assert hidden.status_code == 404
        print("FastAPI Bob detail:", hidden.status_code)


def verify_django(base_url, database):
    with httpx.Client(base_url=base_url, timeout=4, trust_env=False) as browser:
        login_token = form_token(browser.get("/accounts/login/"))
        before_login = browser.cookies["csrftoken"]
        login(browser, "alice", token=login_token)
        assert browser.cookies["csrftoken"] != before_login

        failure = browser.post("/books/new/", data={**BOOK, "csrfmiddlewaretoken": login_token})
        assert failure.status_code == 403
        with closing(sqlite3.connect(database)) as connection:
            book = connection.execute(
                "SELECT isbn FROM library_book WHERE isbn = ?", (BOOK["isbn"],)
            ).fetchone()
            audit_count, = connection.execute("SELECT COUNT(*) FROM library_bookevent").fetchone()
        assert book is None
        assert audit_count == 0
        print("Django fault: 403, login rotated the CSRF secret, no committed book or audit row")

        token = form_token(browser.get("/books/new/"))
        success = browser.post("/books/new/", data={**BOOK, "csrfmiddlewaretoken": token})
        assert success.status_code == 302
        detail = browser.get(success.headers["location"])
        assert detail.status_code == 200 and BOOK["title"] in detail.text
        rows = django_rows(database)
        assert rows == [(*BOOK.values(), "alice", "created")]
        print("Django repaired: 302 then 200, book/owner/audit committed:", rows[0])

    with httpx.Client(base_url=base_url, timeout=4, trust_env=False) as bob:
        login(bob, "bob")
        hidden = bob.get("/books/detail/", params=DETAIL)
        assert hidden.status_code == 404
        print("Django Bob detail:", hidden.status_code)


def main():
    with TemporaryDirectory(prefix="reading-list-comparison-") as scratch:
        folder = Path(scratch)
        environment = prepare_state(folder)
        with both_servers(folder, environment) as (fastapi_url, django_url):
            verify_fastapi(fastapi_url, environment["READING_API_DB"])
            verify_django(django_url, environment["READING_SITE_DB"])


if __name__ == "__main__":
    main()
