import sqlite3
from contextlib import closing
from pathlib import Path


class DuplicateBook(Exception):
    pass


class ReadingRepository:
    def __init__(self, path: str | Path) -> None:
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, autocommit=True)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        connection.autocommit = False
        return connection

    def initialize(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    isbn TEXT PRIMARY KEY NOT NULL,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS book_events (isbn TEXT NOT NULL, action TEXT NOT NULL)
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS book_owners (
                    isbn TEXT PRIMARY KEY NOT NULL REFERENCES books(isbn),
                    actor TEXT NOT NULL
                )
            """)

    def add(self, book: dict[str, str], actor: str) -> None:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("""
                INSERT INTO books (isbn, title, author) VALUES (:isbn, :title, :author)
                ON CONFLICT(isbn) DO NOTHING
            """, book)
            if cursor.rowcount == 0:
                raise DuplicateBook
            connection.execute(
                "INSERT INTO book_events (isbn, action) VALUES (?, 'created')",
                (book["isbn"],),
            )
            connection.execute(
                "INSERT INTO book_owners (isbn, actor) VALUES (?, ?)",
                (book["isbn"], actor),
            )

    def list_visible(self, actor: str) -> list[dict[str, str]]:
        with closing(self._connect()) as connection:
            rows = connection.execute("""
                SELECT books.isbn, books.title, books.author
                FROM books LEFT JOIN book_owners ON books.isbn = book_owners.isbn
                WHERE book_owners.actor IS NULL OR book_owners.actor = ?
                ORDER BY books.isbn
            """, (actor,))
            return [dict(row) for row in rows]

    def find_visible(self, isbn: str, actor: str) -> dict[str, str] | None:
        with closing(self._connect()) as connection:
            row = connection.execute("""
                SELECT books.isbn, books.title, books.author
                FROM books LEFT JOIN book_owners ON books.isbn = book_owners.isbn
                WHERE books.isbn = ? AND (book_owners.actor IS NULL OR book_owners.actor = ?)
            """, (isbn, actor)).fetchone()
            return None if row is None else dict(row)
