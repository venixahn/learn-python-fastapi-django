# 33 — Templates, forms, sessions, and permissions

[Roadmap](../ROADMAP.md) · [Previous · 32 — Transactions and concurrent writes](32-transactions-and-concurrent-writes.md) · [Next · 34 — Testing, caching, and the sync/async boundary](34-testing-caching-and-the-sync-async-boundary.md)

**Goal.** Follow a form submission through session authentication, CSRF checking, validation, an atomic database write, and a redirect.

## One request crosses several boundaries

Use the browser site in [manage.py](../../code/part-7-django/33-templates-forms-sessions-and-permissions/manage.py). The [URL configuration](../../code/part-7-django/33-templates-forms-sessions-and-permissions/reading_site/urls.py) connects `/books/`, `/books/new/`, and `/books/detail/?isbn=...` to [views](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/views.py). Login uses Django's `LoginView` and the site's [login template](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/templates/registration/login.html).

1. Session middleware attaches the session. Authentication middleware attaches a lazy `request.user`. When a view tests whether the user is authenticated, Django can recover the user from the session.
2. CSRF middleware checks unsafe requests before calling the view. The [form template](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/templates/library/create.html) includes a masked token via `{% csrf_token %}`. A missing token produces 403 even with a signed-in session.
3. The view binds the POST fields to [`BookForm`](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/forms.py). Each field must contain nonblank UTF-8 text. `strip=False` preserves accepted text, including the exact ISBN, and the actor comes from the session.
4. [`create_book`](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/services.py) writes the book and its audit event inside one `atomic()` block. A savepoint allows a uniqueness failure to become a form error. An audit failure exits the outer block and rolls back the book.
5. A successful submit redirects to a GET that renders the [detail template](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/templates/library/detail.html). Refreshing that page repeats the read. The template engine escapes text by default, so a title containing angle brackets renders as text. [Django authentication in requests](https://docs.djangoproject.com/en/5.2/topics/auth/default/#authentication-in-web-requests) · [Django CSRF reference](https://docs.djangoproject.com/en/5.2/ref/csrf/) · [Django template escaping](https://docs.djangoproject.com/en/5.2/ref/templates/language/#automatic-html-escaping)

```mermaid
flowchart LR
    Form["POST form and CSRF token"] --> Session["Middleware finds the actor"]
    Session --> Validate["View validates form"]
    Validate --> Write["Atomic book and audit write"]
    Write --> Redirect["302 to detail URL"]
    Redirect --> HTML["GET renders escaped HTML"]
```

## Apply visibility before serving the record

[`BookQuerySet.visible_to`](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/models.py) filters both read views at the database. A user sees shared rows and their own rows, and a hidden detail returns the same 404 as a missing one. As in [lesson 26](../part-6-fastapi/26-auth-authorization-and-api-errors.md), both actors can learn whether a proposed ISBN is unavailable by attempting a create. The browser redisplays the bound form and its error, while the API returns 409. The shared records use Django's own schema, with seed data passed as JSON Lines.

Django's [admin registration](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/admin.py) combines `ModelAdmin` declarations with model metadata to construct forms, columns, and related fields. Staff permissions govern the admin. It is a separate trusted interface from the per-owner browser pages. [Django admin reference](https://docs.djangoproject.com/en/5.2/ref/contrib/admin/)

## Follow both browser outcomes

Follow the [Part 7 setup](../ROADMAP.md#part-7--django-in-depth). The [browser probe](../../code/part-7-django/33-templates-forms-sessions-and-permissions/trace_browser.py) creates a temporary database, runs migrations and fixture setup, then uses Django's test client with CSRF enforcement enabled. It checks committed audit state as well as the final HTML and status codes.

```sh
python code/part-7-django/33-templates-forms-sessions-and-permissions/trace_browser.py
```

```text
Anonymous list: 302 /accounts/login/?next=/books/
Alice signs in: 302 session cookie issued
Missing form token: 403
Valid form: 302 then 200 with escaped title
Duplicate form: 200 one committed audit event
Bob: 404 for Alice's book; shared book visible
Admin registered: True; columns: isbn, title, author, owner
```

To explore the site in a browser, keep this temporary SQLite path in the shell while running the commands. The [initial migration](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/migrations/0001_initial.py) sets up the reading-list schema. The [seed command](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/management/commands/seed_reading_list.py) adds fixture users and optional shared books from [lesson 16's input](../part-3-python-projects/16-testing-tooling-and-releases.md). It preserves any existing ISBN, including an owned record. The entire import and fixture setup use a single transaction.

```sh
project=code/part-7-django/33-templates-forms-sessions-and-permissions
reading_work=$(mktemp -d)
export READING_SITE_DB="$reading_work/reading.sqlite3"
python "$project/manage.py" migrate --noinput --verbosity 0
python "$project/manage.py" seed_reading_list --source code/part-3-python-projects/16-testing-tooling-and-releases/examples/books.jsonl
READING_SITE_DEBUG=1 python "$project/manage.py" runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/books/`. Sign in as `alice` with `alice-reading-fixture`, add a private book, then sign out and sign in as `bob` with `bob-reading-fixture`. These credentials belong to the loopback exercise. Stop the server with Ctrl-C after viewing the pages.

## Recap

- A signed-in session identifies an actor. CSRF checks the provenance of the unsafe request, and the form checks field values.
- Apply ownership in list and detail queries, and commit book and audit rows together.
- Follow POST through its redirect and test the resulting HTML and stored rows.
