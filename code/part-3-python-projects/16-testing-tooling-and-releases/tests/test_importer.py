import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from reading_list.cli import main
from reading_list.importer import Book, ImportFailure, import_books, read_books


FIRST = '{"isbn":"first","title":"The Odyssey","author":"Homer"}'
SECOND = '{"isbn":"second","title":"Emma","author":"Jane Austen"}'


@pytest.fixture
def import_paths(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "books.jsonl", tmp_path / "reading.sqlite3"


def get_books(database: Path) -> list[tuple[str, str, str]]:
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            "SELECT isbn, title, author FROM books ORDER BY isbn"
        ).fetchall()


def test_parser_reads_one_record_at_a_time():
    books = read_books(iter([FIRST, "{invalid"]))
    assert next(books) == (1, Book("first", "The Odyssey", "Homer"))
    with pytest.raises(ImportFailure, match="line 2: invalid JSON"):
        next(books)


def test_import_commits_valid_records(import_paths):
    source, database = import_paths
    source.write_text(f"{FIRST}\n{SECOND}\n", encoding="utf-8")

    assert import_books(source, database) == 2
    assert get_books(database) == [
        ("first", "The Odyssey", "Homer"),
        ("second", "Emma", "Jane Austen"),
    ]


def test_malformed_second_line_rolls_back_only_new_work(import_paths):
    source, database = import_paths
    source.write_text(f"{FIRST}\n", encoding="utf-8")
    import_books(source, database)
    source.write_text(f"{SECOND}\n{{invalid\n", encoding="utf-8")

    with pytest.raises(ImportFailure, match="line 2: invalid JSON"):
        import_books(source, database)
    assert get_books(database) == [("first", "The Odyssey", "Homer")]


def test_duplicate_isbn_rolls_back_new_rows(import_paths):
    source, database = import_paths
    source.write_text(f"{FIRST}\n", encoding="utf-8")
    import_books(source, database)
    source.write_text(f"{SECOND}\n{FIRST}\n", encoding="utf-8")

    with pytest.raises(ImportFailure, match="line 2: duplicate ISBN"):
        import_books(source, database)
    assert get_books(database) == [("first", "The Odyssey", "Homer")]


@pytest.mark.parametrize("title", ["null", "42", '"  "'])
def test_rejects_invalid_field_types_and_blank_strings(title):
    record = f'{{"isbn":"third","title":{title},"author":"Author"}}'
    with pytest.raises(ImportFailure, match="line 1: title must be a nonblank string"):
        next(read_books(iter([record])))


def test_rejects_non_json_number_in_additional_field():
    record = FIRST[:-1] + ',"rating":NaN}'
    with pytest.raises(ImportFailure, match="line 1: invalid JSON"):
        next(read_books(iter([record])))


def test_rejects_unpaired_surrogate_before_sqlite_encoding():
    record = r'{"isbn":"third","title":"\ud800","author":"Author"}'
    with pytest.raises(ImportFailure, match="line 1: title must be valid Unicode"):
        next(read_books(iter([record])))


def test_cli_reports_a_failed_import(import_paths, caplog, capsys):
    source, database = import_paths
    source.write_text("{invalid\n", encoding="utf-8")

    assert main([str(source), str(database)]) == 1
    assert "Import failed: line 1: invalid JSON" in caplog.text
    assert capsys.readouterr().out == ""
