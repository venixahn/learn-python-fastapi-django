import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from library.forms import BookForm
from library.models import Book


def reject_non_json_number(value):
    raise ValueError(f"Invalid JSON number: {value}")


class Command(BaseCommand):
    help = "Seed local-only fixture identities and one shared book."

    def add_arguments(self, parser):
        parser.add_argument("--source", type=Path, help="Also import shared books from UTF-8 JSONL.")

    def handle(self, *args, **options):
        users = get_user_model().objects
        with transaction.atomic():
            for username in ("alice", "bob"):
                user, created = users.get_or_create(username=username)
                if created:
                    user.set_password(f"{username}-reading-fixture")
                    user.save(update_fields=["password"])
            Book.objects.get_or_create(
                isbn="shared/odyssey",
                defaults={"title": "The Odyssey", "author": "Homer"},
            )
            if source := options["source"]:
                imported = self.import_shared(source)
        self.stdout.write("Local fixtures ready: alice, bob, and shared/odyssey.")
        if source:
            self.stdout.write(f"Imported {imported} new shared books.")

    def import_shared(self, path):
        imported = 0
        try:
            with path.open(encoding="utf-8") as source:
                for number, line in enumerate(source, start=1):
                    try:
                        record = json.loads(line, parse_constant=reject_non_json_number)
                    except (ValueError, RecursionError) as error:
                        raise CommandError(f"Line {number}: invalid JSON.") from error
                    fields = ("isbn", "title", "author")
                    if not isinstance(record, dict) or any(
                        not isinstance(record.get(field), str) for field in fields
                    ):
                        raise CommandError(f"Line {number}: expected three string fields.")
                    form = BookForm(record)
                    if not form.is_valid():
                        raise CommandError(f"Line {number}: invalid book fields.")
                    _, created = Book.objects.get_or_create(
                        isbn=record["isbn"],
                        defaults={"title": record["title"], "author": record["author"]},
                    )
                    imported += created
        except (OSError, UnicodeError) as error:
            raise CommandError(f"Cannot read {path}: {error}") from error
        return imported
