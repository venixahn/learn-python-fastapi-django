from django.apps import apps
from django.db import models

from reading_lab.trace import events


events.append(
    f"models: imported with apps_ready={apps.apps_ready}, models_ready={apps.models_ready}"
)


class Author(models.Model):
    name = models.CharField(max_length=120)


class Tag(models.Model):
    name = models.CharField(max_length=80, unique=True)


class Book(models.Model):
    isbn = models.CharField(max_length=80, unique=True)
    title = models.CharField(max_length=200)
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name="books")
    tags = models.ManyToManyField(Tag, related_name="books")
    available_copies = models.PositiveIntegerField(default=1)
    shelf_key = models.CharField(max_length=200)

    class Meta:
        indexes = [models.Index(fields=["author", "title"], name="lab_author_title_idx")]
