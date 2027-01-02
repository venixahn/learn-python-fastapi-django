from pathlib import Path
import sys

from django.core.management import call_command
from django.db.migrations.recorder import MigrationRecorder
from django.test.utils import CaptureQueriesContext


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "29-startup-and-the-request-lifecycle"))
from reading_lab.sandbox import database_lab, migrate


def main():
    with database_lab() as connection:
        from reading_lab.catalog.models import Book

        title_field = Book._meta.get_field("title")
        print("metaclass:", type(Book).__name__)
        print("field:", type(title_field).__name__, title_field.model is Book, title_field.column)
        print("class namespace:", type(vars(Book)["title"]).__name__)
        print("table:", Book._meta.db_table)

        historic = migrate(connection, "0001_initial")
        OldBook = historic.get_model("catalog", "Book")
        OldAuthor = historic.get_model("catalog", "Author")
        author = OldAuthor.objects.create(name="Jane Austen")
        OldBook.objects.create(isbn="fixture-1", title="Pride and Prejudice", author=author)
        assert OldBook is not Book
        assert "shelf_key" not in {field.name for field in OldBook._meta.get_fields()}
        print("before migration:", OldBook.objects.count(), "book; shelf_key absent")

        with CaptureQueriesContext(connection) as operations:
            migrate(connection, "0002_shelf_key")
        evidence = (
            ("add nullable column", 'ALTER TABLE "catalog_book" ADD COLUMN "shelf_key"'),
            ("backfill existing rows", 'UPDATE "catalog_book" SET "shelf_key"'),
            ("rebuild for non-null", 'CREATE TABLE "new__catalog_book"'),
            ("create composite index", 'CREATE INDEX "lab_author_title_idx"'),
        )
        for label, prefix in evidence:
            observed = any(query["sql"].startswith(prefix) for query in operations)
            assert observed, label
            print(f"SQL {label}: {observed}")
            if label != "rebuild for non-null":
                print(next(query["sql"] for query in operations if query["sql"].startswith(prefix)))

        migrated = Book.objects.get(isbn="fixture-1")
        assert migrated.title == "Pride and Prejudice"
        assert migrated.shelf_key == "pride and prejudice"
        print("after migration:", migrated.title, "→", migrated.shelf_key)
        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, Book._meta.db_table)
        shelf_column = next(column for column in columns if column.name == "shelf_key")
        assert not shelf_column.null_ok
        print("shelf_key nullable:", shelf_column.null_ok)
        history = MigrationRecorder(connection).applied_migrations()
        print("history:", [name for app, name in sorted(history) if app == "catalog"])
        call_command("makemigrations", "catalog", check=True, dry_run=True, verbosity=0)


if __name__ == "__main__":
    main()
