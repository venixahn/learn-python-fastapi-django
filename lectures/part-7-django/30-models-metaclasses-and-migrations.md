# 30 — Models, metaclasses, and migrations

[Roadmap](../ROADMAP.md) · [Previous · 29 — Startup and the request lifecycle](29-startup-and-the-request-lifecycle.md) · [Next · 31 — QuerySets, SQL, and performance](31-querysets-sql-and-performance.md)

**Goal.** Follow a declared field into model metadata, then add and populate a column while preserving an existing row.

**Question.** When Python executes `title = models.CharField(max_length=200)`, where does that field go? If you add a similar field to an app with an existing book, what makes the database column appear, and what value will that book receive?

## Follow one field through class creation

The [Book model](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/models.py) has several fields and an index. Focus on one declaration.

```python
class Book(models.Model):
    title = models.CharField(max_length=200)
```

In [lesson 08](../part-2-collections-and-runtime/08-type-and-classes.md), a class body's namespace was the input to its metaclass. Here the base class `models.Model` supplies `ModelBase` as the metaclass. The field is an actual `CharField` object before the finished `Book` class exists.

1. Python evaluates `models.CharField(max_length=200)` and stores the resulting object under `title` in the class namespace.
2. `ModelBase.__new__` creates the class. It handles objects with `contribute_to_class` separately from ordinary class attributes and has the field contribute to the new class.
3. The field registers itself with `Book._meta` and installs a `DeferredAttribute` under the instance attribute name. The ORM can look up the field to find its column and constraints. Instance access takes the descriptor path, which can load a deferred value when an instance needs it.

```python
field = Book._meta.get_field("title")
print(type(field).__name__, field.model is Book, field.column)
print(type(vars(Book)["title"]).__name__)
```

Predict the two type names before checking the transcript below. The first expression asks the model's metadata for the field. The second reads the class dictionary directly, where the instance attribute descriptor was installed. Both are tied to the same declaration. [Model metadata API](https://docs.djangoproject.com/en/5.2/ref/models/meta/) · [ModelBase source for Django 5.2.20](https://github.com/django/django/blob/5.2.20/django/db/models/base.py) · [Field source for Django 5.2.20](https://github.com/django/django/blob/5.2.20/django/db/models/fields/__init__.py)

```mermaid
flowchart LR
    Body["Execute the class body"] --> Field["CharField in the namespace"]
    Field --> Meta["ModelBase assembles Book"]
    Meta --> Options["Book._meta holds the field"]
    Meta --> Attribute["Book.title exposes the descriptor"]
```

## Keep three kinds of state in view

Suppose the current `Book` class includes `shelf_key`, but the database was last deployed before that change. You can have all three of these states at once.

| State | Where to inspect it | What it tells you |
| --- | --- | --- |
| Current Python model | `Book._meta.get_field("shelf_key")` | The field the running code expects |
| Historical model | `historical_apps.get_model("catalog", "Book")` | The fields that exist at a selected point in migration history |
| Database schema and records | SQLite inspection and executed SQL | The column, constraint, index, and data that actually exist |

`makemigrations` makes a new migration by comparing the current models with the state reconstructed from the migration files. `migrate` applies the pending operations to the selected database in dependency order and records them as applied. This difference matters when a model change appears in Python before its column appears in a deployed database. [Django migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/)

## Walk one existing book through the change

The example opens a temporary SQLite file and applies [migration 0001](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/migrations/0001_initial.py). It obtains the historical model from that version of the registry and writes a book titled `Pride and Prejudice`. Trying to seed the older database with the current `Book` could generate SQL that includes a column the old table lacks.

[Migration 0002](../../code/part-7-django/29-startup-and-the-request-lifecycle/reading_lab/catalog/migrations/0002_shelf_key.py) needs to give every existing book a shelf key derived from its own title. Here is the sequence and the state the row reaches after each operation.

| Operation | Existing row after this step | What to look for |
| --- | --- | --- |
| `AddField` | Original title and a null `shelf_key` | `ALTER TABLE … ADD COLUMN … NULL` |
| `RunPython` | Original title and `pride and prejudice` | The `UPDATE` identifies the existing row by its primary key |
| `AlterField` | Same values, with the key required by the schema | A replacement SQLite table and a final non-null column |
| `AddIndex` | Same row values | A separate index on `(author_id, title)` |

The backfill uses the registry and database alias passed to the migration. Those two lines let the same operation use schema state appropriate to its position in migration history and the database the runner selected.

```python
Book = apps.get_model("catalog", "Book")
alias = schema_editor.connection.alias
ordered_books = Book.objects.using(alias).order_by("pk")
```

Each batch is materialized before updating the table, then the next batch starts after its last key. That bounds the number of rows held in memory and exhausts the SELECT cursor before the same connection writes to the table. The migration still runs in a single transaction in this SQLite lab. For a large production table, plan how concurrent writes and locks will be handled. [Historical models](https://docs.djangoproject.com/en/5.2/topics/migrations/#historical-models) · [RunPython](https://docs.djangoproject.com/en/5.2/ref/migration-operations/#runpython)

## Worked experiment · Record the actual SQL

Follow the [Django setup](29-startup-and-the-request-lifecycle.md#setup). Run [migrate_books.py](../../code/part-7-django/30-models-metaclasses-and-migrations/migrate_books.py) from the repository root. It drives Django's migration executor against a temporary SQLite file. It prints selected statements from the executed SQL, inspects the final nullability, and checks for unrecorded model changes with `makemigrations --check --dry-run`. Look for the field and descriptor names first. Then read the nullable-column statement, the row update, and the final constraint as three distinct events.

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

## Worked variations

First, load the current model against a database with no tables and change a field on an unsaved instance. Predict whether those operations require the table. Second, migrate a book titled `Straße` forward, reverse the migration, and apply it again. Predict whether reversing it should change the original title.

Run [migration_variations.py](../../code/part-7-django/30-models-metaclasses-and-migrations/migration_variations.py).

```sh
python code/part-7-django/30-models-metaclasses-and-migrations/migration_variations.py
```

```text
Model loaded, table exists: False
Draft title and SQL queries: Edited draft 0
Forward key: strasse
Reversed title: Straße
Reversed schema has shelf_key: False
Reapplied key: strasse
```

Constructing and editing the draft only touches Python state. Persisting it would require the database schema. In the second variation, the data operation's reverse is a no-op because reversing the earlier `AddField` drops the derived column. The original title was never overwritten. When the forward operations run again, the preserved title supplies the same key.

## Check your understanding

A teammate wants to add a required `summary` field to a table with ten thousand books. The summary must be derived individually from each existing book, and the newest model already declares the field. Why should the migration still obtain the historical model through its registry, and at which step should the database start rejecting nulls?

<details>
<summary>Answer</summary>

Add the nullable column, backfill via the historical model at that point in the migration graph, then add the non-null constraint. The historical model's fields match the schema at that step even if a future developer adds or removes columns in the current model. Imposing the constraint after the backfill ensures existing rows have a value before the database starts requiring one.

</details>

## Recap

- Inspect `_meta` for model state and the migration graph for how databases come to match that state.
- Use historical models in a data migration and bind queries to its database alias.
- Prove a migration preserves existing data by applying it to a populated database and checking both rows and schema afterward.
