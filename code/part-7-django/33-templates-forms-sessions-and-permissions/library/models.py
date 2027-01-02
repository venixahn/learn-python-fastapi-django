from django.conf import settings
from django.db import models
from django.db.models import Q


class BookQuerySet(models.QuerySet):
    def visible_to(self, actor):
        return self.filter(Q(owner__isnull=True) | Q(owner=actor))


class Book(models.Model):
    isbn = models.TextField(unique=True)
    title = models.TextField()
    author = models.TextField()
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reading_books",
    )

    objects = BookQuerySet.as_manager()

    def __str__(self):
        return self.title


class BookEvent(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="events")
    action = models.CharField(max_length=20)
