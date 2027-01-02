from pathlib import Path
import sys

from django.test.utils import CaptureQueriesContext


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "29-startup-and-the-request-lifecycle"))
from reading_lab.sandbox import database_lab, migrate


def main():
    with database_lab() as connection:
        from reading_lab.catalog.models import Book

        with CaptureQueriesContext(connection) as queries:
            draft = Book(title="Draft")
            draft.title = "Edited draft"
        with connection.cursor() as cursor:
            tables = connection.introspection.table_names(cursor)
        assert not queries.captured_queries and Book._meta.db_table not in tables
        print("Model loaded, table exists:", Book._meta.db_table in tables)
        print("Draft title and SQL queries:", draft.title, len(queries))

        initial = migrate(connection, "0001_initial")
        Author = initial.get_model("catalog", "Author")
        OldBook = initial.get_model("catalog", "Book")
        author = Author.objects.create(name="Example author")
        OldBook.objects.create(isbn="fixture-2", title="Straße", author=author)
        migrate(connection, "0002_shelf_key")
        assert Book.objects.get(isbn="fixture-2").shelf_key == "strasse"
        print("Forward key:", Book.objects.get(isbn="fixture-2").shelf_key)

        reversed_state = migrate(connection, "0001_initial")
        ReversedBook = reversed_state.get_model("catalog", "Book")
        assert ReversedBook.objects.get(isbn="fixture-2").title == "Straße"
        print("Reversed title:", ReversedBook.objects.get(isbn="fixture-2").title)
        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, Book._meta.db_table)
        assert "shelf_key" not in [column.name for column in columns]
        print("Reversed schema has shelf_key:", "shelf_key" in [column.name for column in columns])

        migrate(connection, "0002_shelf_key")
        key = Book.objects.get(isbn="fixture-2").shelf_key
        assert key == "strasse"
        print("Reapplied key:", key)


if __name__ == "__main__":
    main()
