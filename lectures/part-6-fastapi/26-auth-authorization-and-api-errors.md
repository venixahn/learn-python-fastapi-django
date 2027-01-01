# 26 — Auth, authorization, and API errors

[Roadmap](../ROADMAP.md) · [Previous · 25 — Dependencies, lifespan, and persistence](25-dependencies-lifespan-and-persistence.md) · [Next · 27 — Sync, async, streaming, and WebSockets](27-sync-async-streaming-and-websockets.md)

**Goal.** Identify the caller, restrict which records the caller can read, and give clients a consistent way to interpret failures.

The [reading-list API](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/reading_api.py) now accepts three operations. It keeps the same `isbn`, `title`, and `author` fields and the `books` table used by the [importer](../part-3-python-projects/16-testing-tooling-and-releases.md). It preserves accepted text, including spaces, and treats ISBNs as opaque identifiers.

| Operation | Meaning |
| --- | --- |
| `GET /books` | List visible books in ISBN order. |
| `GET /book?isbn=...` | Read one visible book. A query parameter can carry an identifier such as `collection/1` without interpreting the slash as a route separator. |
| `POST /books` | Create a book owned by the authenticated caller. The database transaction writes the book, ownership row, and audit event together. |

## Identify the caller before applying a record policy

`HTTPBearer` reads an `Authorization: Bearer ...` header and contributes the bearer scheme to OpenAPI. The dependency sets `auto_error=False` so the application can handle missing credentials in its own error format. `current_actor` maps the public fixture strings `fixture-alice` and `fixture-bob` to two actors. A missing or unrecognized fixture token gets HTTP 401 with the `WWW-Authenticate: Bearer` challenge. Fixture tokens only support the loopback lab. A deployed service needs an actual identity system and transport protection. [FastAPI HTTPBearer reference](https://fastapi.tiangolo.com/reference/security/#fastapi.security.HTTPBearer)

The [SQLite repository](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/reading_storage.py) applies the record policy to both read queries:

- A book with an ownership row is visible to the actor named in that row.
- A book with no ownership row is shared with authenticated callers. This includes records produced by the prior importer.
- The single-book lookup uses 404 for either a missing book or one hidden from this caller. A 403 can be a better contract when callers are meant to know a resource exists but lack permission to perform the operation.

The unique ISBN constraint is global. An attempt to create an already-used ISBN receives the same generic 409 for either actor. This still discloses whether that ISBN is available for creation. The 404 policy covers the read route only. For a product that needs independent private collections, resolve identifier scope and conflict behavior together.

Ownership comes from the credential dependency, so the client supplies book data but the server selects the actor who owns the new row. The repository binds user-controlled values as SQL parameters. Each operation opens and closes its SQLite connection on the thread doing the work. It enables foreign keys before beginning the managed transaction. As in lesson 25, the write commits before the endpoint returns 201. [SQLite foreign-key enforcement](https://www.sqlite.org/foreignkeys.html#fk_enable)

## Map failures to an HTTP contract

An error response has an outer `error` object with a machine-readable `code` and a human-readable `message`. Validation failures also include `details` with locations and error types. The validation handler deliberately sends those selected fields and avoids echoing raw rejected values. Database failures handled here return a generic message. Framework HTTP errors pass their headers through the handler so HTTP semantics such as `Allow` remain available. The OpenAPI `responses` entries document the custom error shape. Test the emitted JSON as well because a documented response model does not transform a directly returned `JSONResponse`. [FastAPI exception handlers](https://fastapi.tiangolo.com/tutorial/handling-errors/#install-custom-exception-handlers) · [Additional OpenAPI responses](https://fastapi.tiangolo.com/advanced/additional-responses/)

Keep parsing order in mind. In this FastAPI version, malformed JSON may be rejected before dependency resolution, producing 422 for anonymous input. A well-formed object with missing fields reaches dependency resolution. In this endpoint the missing identity produces 401 before the body model reports its missing fields. Supplying a valid actor makes the body validation errors observable. The status tells the client which boundary stopped this request.

## Compare the same record from two actors

Follow the [Part 6 setup](../ROADMAP.md#part-6--fastapi-in-depth), then run [check_api.py](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/check_api.py) from the repository root. The test seeds a shared book in a temporary database, creates a private book as Alice, and checks read access as both actors. It queries committed ownership and audit rows through a separate connection.

```sh
python code/part-6-fastapi/26-auth-authorization-and-api-errors/check_api.py
```

```text
missing identity: 401 authentication_required
unknown token: 401 authentication_required
malformed anonymous: 422 invalid_request
invalid shape anonymous: 401 authentication_required
invalid shape as Alice: 422 invalid_request
Alice creates: 201 {'isbn': 'collection/1', 'title': 'Dune', 'author': 'Frank Herbert'}
Alice detail: 200 {'isbn': 'collection/1', 'title': 'Dune', 'author': 'Frank Herbert'}
Bob requests Alice's book: 404 book_not_found
Bob requests missing book: 404 book_not_found
Alice list: 200 [{'isbn': 'collection/1', 'title': 'Dune', 'author': 'Frank Herbert'}, {'isbn': 'imported', 'title': 'The Odyssey', 'author': 'Homer'}]
Bob list: 200 [{'isbn': 'imported', 'title': 'The Odyssey', 'author': 'Homer'}]
Bob reads imported book: 200 {'isbn': 'imported', 'title': 'The Odyssey', 'author': 'Homer'}
Alice repeats ISBN: 409 isbn_conflict
Bob tries same ISBN: 409 isbn_conflict
unregistered route: 404 http_error
OpenAPI: HTTPBearer and ErrorResponse for POST validation errors
database: one committed ownership row and audit event
```

## Serve the API on loopback

The [server entry point](../../code/part-6-fastapi/26-auth-authorization-and-api-errors/serve.py) accepts a SQLite database path. Use a new temporary database to reproduce the output below. A database produced by the lesson 16 importer also works and its records appear in the authenticated list.

```sh
demo_dir=$(mktemp -d)
python code/part-6-fastapi/26-auth-authorization-and-api-errors/serve.py "$demo_dir/reading.sqlite3" --port 8000
```

From a second terminal, make one anonymous request, create a book as Alice, then list her visible records. Stop the server with Ctrl-C after the requests.

```sh
curl -sS -w '\n%{http_code}\n' http://127.0.0.1:8000/books
curl -sS -w '\n%{http_code}\n' -H 'Authorization: Bearer fixture-alice' --json '{"isbn":"demo-1","title":"Emma","author":"Jane Austen"}' http://127.0.0.1:8000/books
curl -sS -w '\n%{http_code}\n' -H 'Authorization: Bearer fixture-alice' http://127.0.0.1:8000/books
```

```text
{"error":{"code":"authentication_required","message":"A valid fixture bearer token is required."}}
401
{"isbn":"demo-1","title":"Emma","author":"Jane Austen"}
201
[{"isbn":"demo-1","title":"Emma","author":"Jane Austen"}]
200
```

## Recap

- Authentication determines the actor. Authorization uses the actor and the record's ownership to decide what the actor can do.
- Keep API error bodies predictable and preserve the HTTP headers that clients need.
- Test the same record as multiple actors and check both single-record and collection endpoints.
