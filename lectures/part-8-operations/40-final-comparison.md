# 40 — Final comparison

[Roadmap](../ROADMAP.md) · [Previous · 39 — Deploy and verify](39-deploy-and-verify.md)

**Goal.** Trace the same write through both frameworks, locate two failures at different boundaries, and verify both repairs against the database.

The same book write fails with 500 in one app and 403 in the other. Start with the boundary that could have produced each status, then use a fresh database connection to see what happened.

## Trace the write paths

Both apps create a book owned by Alice from the same `isbn`, `title`, and `author` values. The slash in the ISBN remains data. Each workflow writes the book, its ownership, and its audit event in one transaction. Ownership lives in a separate row in the FastAPI example and on the book's foreign key in the Django model.

| Boundary | FastAPI JSON API | Django browser form |
| --- | --- | --- |
| Establish the request path | Calling [the app factory](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/reading_api.py) registers `POST /books`. Lifespan builds the repository and initializes its schema before serving. | Django initializes the [settings and app registry](../../code/part-7-django/33-templates-forms-sessions-and-permissions/reading_site/settings.py) and serves HTTP through the ASGI handler. The [URL configuration](../../code/part-7-django/33-templates-forms-sessions-and-permissions/reading_site/urls.py) maps `/books/new/` to the create view. |
| Validate and authorize | FastAPI selects the route, parses JSON, resolves the bearer identity and repository dependencies, and validates the typed book argument. The route derives ownership from that identity. | Session and authentication middleware supply `request.user`. CSRF middleware checks the form POST, the view requires login, and [the form](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/forms.py) validates fields before the view assigns ownership from `request.user`. |
| Write and commit | The sync endpoint calls [the repository](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/reading_storage.py) on a worker thread. The transaction context commits the book, owner, and audit inserts together. | [The view](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/views.py) calls [the write service](../../code/part-7-django/33-templates-forms-sessions-and-permissions/library/services.py), where `transaction.atomic()` groups the book and audit writes. |
| Respond | FastAPI serializes the response model and sends 201 with the new book. | Django sends 302 after the transaction. The browser separately fetches the detail page and receives 200. |

Consult [lesson 23](../part-6-fastapi/23-route-registration-and-dispatch.md) and [lesson 29](../part-7-django/29-startup-and-the-request-lifecycle.md) for instrumented registration and startup paths. Here the trace connects application source to a real HTTP transcript and committed database state.

## Diagnose from evidence at the failing boundary

**FastAPI returns 500.** The lab temporarily renames the audit table in a private test database to reproduce a deployment schema mismatch. Request validation and authorization let the write reach the repository. The first insert can run, but the audit insert cannot find its table. The response exposes only the generic database error. An independent connection checks `sqlite_schema` for the missing table and queries the book and ownership tables directly. Neither write survived. Restoring the table and replaying the same request returns 201. A fresh connection now finds the expected book, owner, and event. Run real schema fixes using the application's migration mechanism.

**Django returns 403.** The client captures a form token before login and sends it on a create request after login. The lab checks the CSRF cookie changed when login rotated the secret. The later POST fails CSRF validation before the view's write service runs. A direct query finds no book. The repair is to fetch the create form with the authenticated session, then submit the rendered token from that form. The POST returns 302 and its detail GET returns 200. A fresh connection sees the same committed business values as the FastAPI write. [Django CSRF protection](https://docs.djangoproject.com/en/5.2/ref/csrf/#how-it-works)

Finally, Bob requests the private book through both HTTP applications and gets 404 in each. That check protects the intended visibility rule even though the frameworks use different session and serialization mechanisms.

## Walk the failure and repair as two controlled variations

**FastAPI, change only the database schema.** Keep the request, bearer and input fixed. With the audit table unavailable, the insert of the book can begin and the audit insert fails. Leaving the transaction rolls back the write. The script queries the base book and owner tables directly. After restoring the table it sends the same request; the committed join now contains the book, Alice's ownership, and the `created` event.

**Django, change only the token used to submit.** Login regenerates the CSRF secret. A form token obtained before login fails validation when paired with the new cookie. The response is 403 before the view enters the transaction. The script reads an authenticated form and resubmits:

```python
token = form_token(browser.get("/books/new/"))
success = browser.post("/books/new/", data={**BOOK, "csrfmiddlewaretoken": token})
```

The response is a redirect, and fetching its target gives 200. Inspect the stored values as well as the final status. Bob's 404 then verifies the same visibility invariant for both successful writes.

## Run the experiment

Follow the [shared environment setup](../part-7-django/29-startup-and-the-request-lifecycle.md#setup), then run [the comparison](../../code/part-8-operations/40-final-comparison/compare_writes.py) from the repository root. It reuses the [lesson 39 deployment harness](../../code/part-8-operations/39-deploy-and-verify/deploy_lab.py) to run and clean up the two local HTTP processes with isolated database files.

```sh
python code/part-8-operations/40-final-comparison/compare_writes.py
```

```text
FastAPI fault: 500, audit table missing, no partial book or owner
FastAPI repaired: 201, book/owner/audit committed: ('private/fast-and-django', 'Python in practice', 'Example Author', 'alice', 'created')
FastAPI Bob detail: 404
Django fault: 403, login rotated the CSRF secret, no committed book or audit row
Django repaired: 302 then 200, book/owner/audit committed: ('private/fast-and-django', 'Python in practice', 'Example Author', 'alice', 'created')
Django Bob detail: 404
```

## Check your understanding

Suppose an authorized create appears to fail at the client after sending the body. What evidence would let you decide whether to report failure or look for an existing record before retrying?

<details>
<summary>Answer</summary>

Locate the operation in server logs and read the committed state for the intended ISBN using an authorized lookup. A disconnect can occur after commit but before the response reaches the client. In this project the ISBN, stored fields, and committed audit event are evidence. If the row may have predated the request, compare the payload with the stored values and correlate the server logs with a request identifier before attributing it to this attempt. Replaying the request may only encounter a duplicate.

</details>

## Recap

- Locate a failure in the request path before choosing a fix.
- Preserve the operation and its inputs when measuring the repair.
- Check the external response, stored state, and visibility together.
