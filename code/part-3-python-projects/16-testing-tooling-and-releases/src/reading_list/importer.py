import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


class ImportFailure(ValueError):
    """One input record prevented the import from completing."""


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str
    author: str


def required_string(record: dict[str, object], field: str, line_number: int) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ImportFailure(f"line {line_number}: {field} must be a nonblank string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ImportFailure(f"line {line_number}: {field} must be valid Unicode") from error
    return value


def reject_non_json_number(value: str) -> None:
    raise ValueError(f"invalid JSON number: {value}")


def read_books(lines: Iterator[str]) -> Iterator[tuple[int, Book]]:
    for line_number, line in enumerate(lines, start=1):
        try:
            record: object = json.loads(line, parse_constant=reject_non_json_number)
        except (ValueError, RecursionError) as error:
            raise ImportFailure(f"line {line_number}: invalid JSON") from error

        if not isinstance(record, dict):
            raise ImportFailure(f"line {line_number}: expected a JSON object")
        yield line_number, Book(
            isbn=required_string(record, "isbn", line_number),
            title=required_string(record, "title", line_number),
            author=required_string(record, "author", line_number),
        )


def import_books(source_path: Path, database_path: Path) -> int:
    count = 0
    with source_path.open(encoding="utf-8") as source:
        with closing(sqlite3.connect(database_path, autocommit=False)) as connection:
            with connection:
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS books (
                        isbn TEXT PRIMARY KEY NOT NULL,
                        title TEXT NOT NULL,
                        author TEXT NOT NULL
                    )"""
                )
                for line_number, book in read_books(source):
                    try:
                        connection.execute(
                            "INSERT INTO books (isbn, title, author) VALUES (?, ?, ?)",
                            (book.isbn, book.title, book.author),
                        )
                    except sqlite3.IntegrityError as error:
                        if error.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY:
                            raise
                        raise ImportFailure(f"line {line_number}: duplicate ISBN") from error
                    count += 1
    return count
