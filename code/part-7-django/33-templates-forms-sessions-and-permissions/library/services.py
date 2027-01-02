from django.db import IntegrityError, transaction

from library.models import Book, BookEvent


class DuplicateBook(Exception):
    """An attempted insert reused an existing ISBN."""


def create_book(*, actor, isbn, title, author):
    with transaction.atomic():
        try:
            # A savepoint restores a usable transaction if the insert fails.
            with transaction.atomic():
                book = Book.objects.create(isbn=isbn, title=title, author=author, owner=actor)
        except IntegrityError as error:
            if Book.objects.filter(isbn=isbn).exists():
                raise DuplicateBook() from error
            raise
        BookEvent.objects.create(book=book, action="created")
    return book
