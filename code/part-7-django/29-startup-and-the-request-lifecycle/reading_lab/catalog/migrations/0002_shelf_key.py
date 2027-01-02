from django.db import migrations, models


def populate_shelf_key(apps, schema_editor):
    Book = apps.get_model("catalog", "Book")
    alias = schema_editor.connection.alias
    ordered_books = Book.objects.using(alias).order_by("pk")
    remaining = ordered_books
    while True:
        batch = list(remaining[:200])
        if not batch:
            break
        for book in batch:
            book.shelf_key = book.title.casefold()[:200]
            book.save(using=alias, update_fields=["shelf_key"])
        remaining = ordered_books.filter(pk__gt=batch[-1].pk)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [
        migrations.AddField("book", "shelf_key", models.CharField(max_length=200, null=True)),
        migrations.RunPython(populate_shelf_key, migrations.RunPython.noop),
        migrations.AlterField("book", "shelf_key", models.CharField(max_length=200)),
        migrations.AddIndex("book", models.Index(fields=["author", "title"], name="lab_author_title_idx")),
    ]
