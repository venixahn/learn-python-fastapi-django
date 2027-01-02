import os
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import django
from django.core.management import call_command
from django.db import connections
from django.test import Client


def sign_in(client, name):
    page = client.get("/accounts/login/")
    assert page.status_code == 200
    response = client.post("/accounts/login/", {
        "username": name,
        "password": f"{name}-reading-fixture",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    })
    assert response.status_code == 302
    return response


def main():
    with TemporaryDirectory() as temporary, ExitStack() as cleanup:
        os.environ["READING_SITE_DB"] = str(Path(temporary) / "reading.sqlite3")
        os.environ["READING_SITE_HOSTS"] = "testserver"
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "reading_site.settings")
        django.setup()
        cleanup.callback(connections.close_all)
        call_command("migrate", interactive=False, verbosity=0)
        with redirect_stdout(StringIO()):
            call_command("seed_reading_list")

        from django.contrib import admin
        from library.models import Book, BookEvent

        alice = Client(enforce_csrf_checks=True)
        bob = Client(enforce_csrf_checks=True)
        anonymous = alice.get("/books/")
        assert anonymous.status_code == 302
        print("Anonymous list:", anonymous.status_code, anonymous.headers["Location"])
        login = sign_in(alice, "alice")
        assert "sessionid" in alice.cookies
        print("Alice signs in:", login.status_code, "session cookie issued")

        book = {"isbn": "local/1", "title": "  Python <inside>  ", "author": "A. Reader"}
        rejected = alice.post("/books/new/", book)
        assert rejected.status_code == 403 and not BookEvent.objects.exists()
        print("Missing form token:", rejected.status_code)
        page = alice.get("/books/new/")
        assert page.status_code == 200
        book["csrfmiddlewaretoken"] = alice.cookies["csrftoken"].value
        created = alice.post("/books/new/", book)
        assert created.status_code == 302
        detail = alice.get(created.headers["Location"])
        saved = Book.objects.get(isbn="local/1")
        assert saved.title == book["title"] and saved.owner.username == "alice"
        assert b"Python &lt;inside&gt;" in detail.content
        print("Valid form:", created.status_code, "then", detail.status_code, "with escaped title")

        duplicate = alice.post("/books/new/", book)
        assert duplicate.status_code == 200 and b"That ISBN is unavailable." in duplicate.content
        assert BookEvent.objects.filter(book=saved, action="created").count() == 1
        print("Duplicate form:", duplicate.status_code, "one committed audit event")

        sign_in(bob, "bob")
        hidden = bob.get(created.headers["Location"])
        listing = bob.get("/books/")
        assert hidden.status_code == 404 and b"Python" not in listing.content
        assert b"The Odyssey" in listing.content
        print("Bob:", hidden.status_code, "for Alice's book; shared book visible")
        registered = admin.site.is_registered(Book)
        admin_columns = ", ".join(admin.site.get_model_admin(Book).list_display)
        assert registered and saved._meta.get_field("owner").is_relation
        print(f"Admin registered: {registered}; columns: {admin_columns}")


if __name__ == "__main__":
    main()
