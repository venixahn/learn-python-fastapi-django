# 30 — Models, metaclasses, and migrations

[Roadmap](../ROADMAP.md) · [Previous · 29 — Startup and the request lifecycle](29-startup-and-the-request-lifecycle.md) · [Next · 31 — QuerySets, SQL, and performance](31-querysets-sql-and-performance.md)

**Goal.** Follow a declared field into model metadata, then add and populate a column while preserving an existing row.

## The class declaration builds metadata

[Lesson 08](../part-2-collections-and-runtime/08-type-and-classes.md) separated executing a class body from constructing an instance. Apply that distinction to `title = models.CharField(max_length=200)` in the [Book model](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/models.py). The right-hand side constructs a field object when the class body runs. `ModelBase.__new__` assembles the model and attaches objects that implement `contribute_to_class`. The field contributes its metadata to `Book._meta` and installs an attribute descriptor. In the pinned build, `Book._meta.get_field("title")` returns a `CharField`, and the entry under `vars(Book)["title"]` is a `DeferredAttribute`. Both originate in the same declaration and serve different callers. [Model _meta API](https://docs.djangoproject.com/en/5.2/ref/models/meta/) · [ModelBase source for Django 5.2.20](https://github.com/django/django/blob/5.2.20/django/db/models/base.py) · [Fields source for Django 5.2.20](https://github.com/django/django/blob/5.2.20/django/db/models/fields/__init__.py)

The model's metadata describes the desired table. Migration operations describe transitions in schema and migration state. `makemigrations` compares the current model state with the state reconstructed from migration files. `migrate` orders operations through their dependencies, applies the pending work to the selected database, and records what ran. [Django migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/)

## Carry a populated database across two states

The [initial migration](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/migrations/0001_initial.py) creates the author, tag, and book tables. The experiment uses the migration state's historical models to insert a book. That version of `Book` has no `shelf_key`. The [second migration](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/migrations/0002_shelf_key.py) changes the populated table in stages.

1. `AddField` adds a nullable column so existing rows remain valid.
2. `RunPython` uses the historical app registry passed to the migration and the schema editor's database alias. It fills each existing row with the case-folded title, limited to the field's 200 characters. It materializes each batch in primary-key order before updating the same table, so no result cursor remains open during those updates.
3. `AlterField` makes the column non-nullable. SQLite rebuilds the table for this change in the pinned run.
4. `AddIndex` creates the `(author_id, title)` index that the next lesson inspects.

The historical model in a data migration stays at that point in the migration graph. Importing the current model would make an old migration depend on future model changes. The reverse data operation is a no-op here because reversing the earlier `AddField` then drops the derived column. The batches bound the amount read into memory. The migration still has a single transaction, so evaluate write locks and coordinate concurrent writes before applying a similar change to a large table. [Historical models](https://docs.djangoproject.com/en/5.2/topics/migrations/#historical-models) · [RunPython](https://docs.djangoproject.com/en/5.2/ref/migration-operations/#runpython)

## Worked experiment · Record the actual SQL

Follow the [Part 7 setup](../ROADMAP.md#part-7--django-in-depth). Run [migrate_books.py](../../code/part-7-django/30-models-metaclasses-and-migrations/migrate_books.py) from the repository root. It drives Django's migration executor against a temporary SQLite file. It prints selected statements from the executed SQL, inspects the final nullability, and checks for unrecorded model changes with `makemigrations --check --dry-run`.

```sh
python code/part-7-django/30-models-metaclasses-and-migrations/migrate_books.py
```

```text
metaclass: ModelBase
field: CharField True title
class namespace: DeferredAttribute
table: catalog_book
before migration: 1 book; shelf_key absent
SQL add nullable column: True
ALTER TABLE "catalog_book" ADD COLUMN "shelf_key" varchar(200) NULL
SQL backfill existing rows: True
UPDATE "catalog_book" SET "shelf_key" = 'pride and prejudice' WHERE "catalog_book"."id" = 1
SQL rebuild for non-null: True
SQL create composite index: True
CREATE INDEX "lab_author_title_idx" ON "catalog_book" ("author_id", "title")
after migration: Pride and Prejudice → pride and prejudice
shelf_key nullable: False
history: ['0001_initial', '0002_shelf_key']
```

`sqlmigrate` can show SQL for schema operations in a migration. To inspect the writes made by a Python data operation, run the migration on representative data and capture the executed statements as this experiment does. SQLite statement forms can differ from those on other databases.

## Recap

- Inspect `_meta` for model state and the migration graph for how databases come to match that state.
- Use historical models in a data migration and bind queries to its database alias.
- Prove a migration preserves existing data by applying it to a populated database and checking both rows and schema afterward.
