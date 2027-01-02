import asyncio
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import get_ident

import django
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import SynchronousOnlyOperation
from django.core.management import call_command
from django.db import connection, connections
from django.test import AsyncClient, Client, override_settings
from django.test.utils import CaptureQueriesContext


PROJECT = Path(__file__).resolve().parent.parent / "33-templates-forms-sessions-and-permissions"


class SynchronousMiddlewareProbe:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Lab-Middleware-Thread"] = str(get_ident())
        return response


def check_views(alice, bob, Book, BookEvent):
    client = Client()
    client.force_login(alice)
    created = client.post("/books/new/", {"isbn": "alpha", "title": "Alpha", "author": "Reader"})
    assert created.status_code == 302
    assert BookEvent.objects.filter(book__isbn="alpha", action="created").count() == 1
    client.force_login(bob)
    assert client.get(created["Location"]).status_code == 404
    print("Browser checks: redirect, committed audit, private read denied")

    def list_query_count():
        with CaptureQueriesContext(connection) as captured:
            assert client.get("/books/").status_code == 200
        return len(captured)

    before = list_query_count()
    Book.objects.bulk_create([
        Book(isbn=f"shared/{i}", title=f"Title {i}", author="Reader", owner=bob) for i in range(12)
    ])
    after = list_query_count()
    assert before == after == 3
    print(f"List queries before and after 12 owned books: {before}, {after}")


def check_cache(Book):
    def load_count():
        return Book.objects.filter(owner__isnull=True).count()

    cache.clear()
    with CaptureQueriesContext(connection) as first:
        original = cache.get_or_set("lesson34:shared-count", load_count, timeout=60)
    Book.objects.create(isbn="new-shared", title="Shared", author="Reader")
    with CaptureQueriesContext(connection) as second:
        cached = cache.get_or_set("lesson34:shared-count", load_count, timeout=60)
    cache.delete("lesson34:shared-count")
    with CaptureQueriesContext(connection) as third:
        current = cache.get_or_set("lesson34:shared-count", load_count, timeout=60)
    assert (len(first), len(second), len(third)) == (1, 0, 1)
    assert cached == original and current == original + 1
    print(f"Shared count cache: cold {len(first)} query, warm {len(second)}, after delete {len(third)}")
    print("Warm count stayed stale until invalidation:", cached == original)


async def check_async(alice, Book, create_book):
    loop_thread = get_ident()
    try:
        Book.objects.count()
    except SynchronousOnlyOperation:
        print("Direct synchronous ORM in async context: SynchronousOnlyOperation")
    else:
        raise AssertionError("Synchronous database call unexpectedly ran on the event loop")

    try:
        before = await Book.objects.acount()
        book = await sync_to_async(create_book, thread_sensitive=True)(
            actor=alice, isbn="async", title="Async", author="Reader",
        )
        assert book.isbn == "async" and await Book.objects.acount() == before + 1
    finally:
        await sync_to_async(connections.close_all, thread_sensitive=True)()
    print("Async ORM count and one adapted atomic write: committed")

    response = await AsyncClient().get("/health/")
    assert response.status_code == 200
    adapter_thread = int(response["X-Lab-Middleware-Thread"])
    assert adapter_thread != loop_thread
    print("Sync-only middleware in ASGI request used another thread: True")


def main():
    sys.path.insert(0, str(PROJECT))
    with TemporaryDirectory() as temporary, ExitStack() as cleanup:
        os.environ["READING_SITE_DB"] = str(Path(temporary) / "reading.sqlite3")
        os.environ["READING_SITE_HOSTS"] = "testserver"
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "reading_site.settings")
        django.setup()
        cleanup.callback(connections.close_all)
        call_command("migrate", interactive=False, verbosity=0)

        from django.contrib.auth import get_user_model
        from library.models import Book, BookEvent
        from library.services import create_book

        alice = get_user_model().objects.create_user(username="alice")
        bob = get_user_model().objects.create_user(username="bob")
        check_views(alice, bob, Book, BookEvent)
        check_cache(Book)
        with override_settings(MIDDLEWARE=[*settings.MIDDLEWARE, "__main__.SynchronousMiddlewareProbe"]):
            asyncio.run(check_async(alice, Book, create_book))


if __name__ == "__main__":
    main()
