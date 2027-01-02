from pathlib import Path
import sqlite3
import sys

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "29-startup-and-the-request-lifecycle"))
from reading_lab.sandbox import database_lab, migrate


def claim(books, book_id):
    return books.filter(pk=book_id, available_copies__gt=0).update(
        available_copies=F("available_copies") - 1,
    )


def main():
    with database_lab() as first_connection:
        from reading_lab.catalog.models import Author, Book

        migrate(first_connection, "0002_shelf_key")
        author = Author.objects.create(name="Jane Austen")
        book = Book.objects.create(
            isbn="fixture-1", title="Emma", author=author, shelf_key="emma",
        )
        snapshot_a = Book.objects.get(pk=book.pk).available_copies
        snapshot_b = Book.objects.using("other").get(pk=book.pk).available_copies
        assert snapshot_a == snapshot_b == 1

        # Both attempts compute their updates from data read earlier.
        stale_a = Book.objects.filter(pk=book.pk).update(available_copies=snapshot_a - 1)
        stale_b = Book.objects.using("other").filter(pk=book.pk).update(available_copies=snapshot_b - 1)
        assert (stale_a, stale_b) == (1, 1)
        book.refresh_from_db()
        print("stale snapshots:", snapshot_a, snapshot_b)
        print("stale updates reported:", stale_a, stale_b, "→ stored", book.available_copies)
        Book.objects.filter(pk=book.pk).update(available_copies=1)

        with transaction.atomic():
            first_claim = claim(Book.objects, book.pk)
            try:
                claim(Book.objects.using("other"), book.pk)
            except OperationalError as error:
                code = error.__cause__.sqlite_errorcode
                assert code == sqlite3.SQLITE_BUSY
                print("second writer before first commit:", error.__cause__.sqlite_errorname)
            else:
                raise AssertionError("expected SQLite to limit concurrent writers")
        second_claim = claim(Book.objects.using("other"), book.pk)
        assert (first_claim, second_claim) == (1, 0)
        print("conditional updates after retry:", first_claim, second_claim)

        callbacks = []
        with transaction.atomic():
            try:
                with transaction.atomic():
                    transaction.on_commit(lambda: callbacks.append("failed"))
                    Book.objects.create(
                        isbn=book.isbn, title="Duplicate", author=author, shelf_key="duplicate",
                    )
            except IntegrityError:
                print("duplicate rolled back to savepoint")
            assert Book.objects.count() == 1
            transaction.on_commit(lambda: callbacks.append("committed"))
            assert not callbacks
        assert callbacks == ["committed"]
        print("on_commit callbacks:", callbacks)


if __name__ == "__main__":
    main()
