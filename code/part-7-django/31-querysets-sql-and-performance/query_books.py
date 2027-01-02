from pathlib import Path
import sys

from django.test.utils import CaptureQueriesContext


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "29-startup-and-the-request-lifecycle"))
from reading_lab.sandbox import database_lab, migrate


def projection(books):
    return [
        (book.title, book.author.name, tuple(sorted(tag.name for tag in book.tags.all())))
        for book in books
    ]


def main():
    with database_lab() as connection:
        from reading_lab.catalog.models import Author, Book, Tag

        migrate(connection, "0002_shelf_key")
        author = Author.objects.create(name="Jane Austen")
        tag = Tag.objects.create(name="classic")
        for title in ("Emma", "Mansfield Park", "Persuasion"):
            book = Book.objects.create(
                isbn=f"fixture-{title}", title=title, author=author, shelf_key=title.casefold(),
            )
            book.tags.add(tag)

        with CaptureQueriesContext(connection) as construction:
            base = Book.objects.filter(author=author).order_by("title")
        assert len(construction) == 0
        print("build filter and order:", len(construction), "queries")

        labels = []
        for expected_queries in (1, 0):
            with CaptureQueriesContext(connection) as evaluation:
                labels.append([book.title for book in base])
            assert len(evaluation) == expected_queries
            print("iterate same QuerySet:", len(evaluation), "queries")
        assert labels[0] == labels[1] == ["Emma", "Mansfield Park", "Persuasion"]

        with CaptureQueriesContext(connection) as before:
            original = projection(Book.objects.order_by("title"))
        with CaptureQueriesContext(connection) as after:
            optimized = projection(
                Book.objects.select_related("author").prefetch_related("tags").order_by("title")
            )
        assert original == optimized and len(before) == 7 and len(after) == 2
        print("plain relationship access:", len(before), "queries")
        print("joined author and prefetched tags:", len(after), "queries")
        print("first result:", optimized[0])

        query = base.values_list("title", flat=True)
        sql, params = query.query.sql_with_params()
        plan = query.explain()
        with connection.cursor() as cursor:
            cursor.execute(
                "EXPLAIN QUERY PLAN " + sql.replace('FROM "catalog_book"', 'FROM "catalog_book" NOT INDEXED', 1),
                params,
            )
            without_index = [row[3] for row in cursor.fetchall()]
        uses_index = "lab_author_title_idx" in plan
        needs_sort = any("USE TEMP B-TREE FOR ORDER BY" in node for node in without_index)
        assert uses_index and needs_sort
        print("chosen compound index:", uses_index)
        print("forced table scan has a separate sort:", needs_sort)


if __name__ == "__main__":
    main()
