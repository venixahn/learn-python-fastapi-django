from contextlib import closing
from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str
    author: str


class DuplicateBook(Exception):
    pass


def open_database(path):
    # The connection context commits or rolls back, while closing closes it.
    return sqlite3.connect(path, autocommit=False)


def create_schema(path):
    with closing(open_database(path)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS books (
                isbn TEXT PRIMARY KEY NOT NULL,
                title TEXT NOT NULL,
                author TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS book_events (
                isbn TEXT NOT NULL,
                action TEXT NOT NULL
            )
        """)


class BookRepository:
    def __init__(self, path):
        self.path = path

    def add(self, book):
        with closing(open_database(self.path)) as connection, connection:
            inserted = connection.execute(
                """INSERT INTO books (isbn, title, author) VALUES (?, ?, ?)
                   ON CONFLICT(isbn) DO NOTHING""",
                (book.isbn, book.title, book.author),
            )
            if inserted.rowcount == 0:
                raise DuplicateBook(book.isbn)
            connection.execute(
                "INSERT INTO book_events (isbn, action) VALUES (?, ?)", (book.isbn, "created")
            )

    def list(self):
        with closing(open_database(self.path)) as connection, connection:
            rows = connection.execute("SELECT isbn, title, author FROM books ORDER BY isbn")
            return [Book(*row) for row in rows]
