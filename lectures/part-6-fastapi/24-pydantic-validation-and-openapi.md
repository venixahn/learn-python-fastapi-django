# 24 — Pydantic, validation, and OpenAPI

[Roadmap](../ROADMAP.md) · [Previous · 23 — Route registration and dispatch](23-route-registration-and-dispatch.md) · [Next · 25 — Dependencies, lifespan, and persistence](25-dependencies-lifespan-and-persistence.md)

**Goal.** Trace how a JSON request becomes typed Python data and how response validation shapes the JSON clients receive.

**Question.** One `POST /books` sends an ISBN as a number. Another sends a valid book, but the route returns a dictionary without its author. Which request fails before the endpoint, and which one reveals a bug in the endpoint?

A client posting a reading-list record crosses two different boundaries. The input model checks the request before FastAPI calls the endpoint. The output model checks and serializes the returned value before the response goes back over ASGI.

## Decode JSON, then validate the decoded value

In [book_models.py](../../code/part-6-fastapi/24-pydantic-validation-and-openapi/book_models.py), `book: BookInput` tells FastAPI to read the body. In the tested version, FastAPI's request handler reads the body and decodes JSON using Starlette's `Request.json()`. Its input resolution then validates the decoded Python value against the Pydantic model. A malformed JSON document fails before model validation. The example keeps FastAPI's 422 convention for both cases, with different error types and locations. Lesson 22's hand-built app chose 400 for malformed JSON. [FastAPI request body](https://fastapi.tiangolo.com/tutorial/body/) · [FastAPI 0.128.0 request handler source](https://github.com/fastapi/fastapi/blob/0.128.0/fastapi/routing.py#L248)

The example's `RequestValidationError` handler returns the location, message, and type. Returning raw error inputs can echo client data or fail during JSON encoding. The probe sends two values Python's decoder can represent but this endpoint rejects, an escaped unpaired surrogate and a non-finite number. Both produce a printable 422 response.

The model takes the same `isbn`, `title`, and `author` fields used by the importer. `ConfigDict(strict=True)` asks Pydantic to enforce the declared Python types without conversions such as accepting bytes for strings. `Field(min_length=1)` adds an expressible length constraint. The custom `AfterValidator` additionally checks for non-whitespace content and valid UTF-8 text after the string check. The validator preserves the accepted value in full, so `" Emma "` returns with its spaces. Extra input fields are ignored by the model's default configuration.

### Follow one successful write request

The endpoint in the validation checkpoint receives a typed argument and returns a plain dictionary.

```python
@app.post("/books", response_model=BookOutput, status_code=status.HTTP_201_CREATED)
async def create_book(book: BookInput) -> dict[str, object]:
    return {**book.model_dump(), "internal_shelf_code": "reference:A"}
```

1. The route selection from [lesson 23](23-route-registration-and-dispatch.md) has already chosen `create_book`. FastAPI reads the HTTP body and decodes it to Python values.
2. Field checks turn the decoded object into `BookInput`. The title `" Emma "` passes the nonblank check with its original spaces. The endpoint receives the model object rather than the original JSON bytes.
3. The endpoint dumps the model, adds its internal field, and returns the dictionary.
4. FastAPI checks the returned dictionary against `BookOutput` and serializes the public fields. The response body contains `isbn`, `title`, and `author`. It leaves out the shelf code because the output model has no such field.

Keep this route contract in mind. [Lesson 25](25-dependencies-lifespan-and-persistence.md) follows the same operation into an SQLite transaction. [Lesson 26](26-auth-authorization-and-api-errors.md) gives the stored book an owner.

## Strict input depends on the entry point

By default Pydantic can coerce some inputs. In isolation, `TypeAdapter(int).validate_python("12")` produces the integer twelve. Passing `strict=True` makes the same call fail. Check the conversion rules of each type when accepting input from outside your program.

Strict validation can differ between a Python value and raw JSON. JSON lacks a native date type. In the example, direct strict `validate_json` accepts an ISO date string for `date`, while direct strict `validate_python` rejects the equivalent Python string. FastAPI's JSON body path in this lesson decodes JSON before Pydantic validates the result. A result from `validate_json` alone therefore does not establish how an HTTP field behaves. [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)

## Treat the response model as a separate contract

The endpoint returns an ordinary dictionary containing the three book fields and an extra `internal_shelf_code`. The decorator sets `response_model=BookOutput`. FastAPI uses that model when validating and serializing the returned dictionary. Only fields declared by the model reach the client here. The endpoint's `dict[str, object]` return annotation remains useful to Python tooling, while the explicitly supplied response model controls the HTTP schema.

The diagnostic endpoint returns an incomplete dictionary with no `author`. FastAPI raises `ResponseValidationError`, since the server has broken its own response contract. The first test transport exposes that exception for inspection. A transport configured to return the error response gives the client 500. An explicitly returned framework `Response` follows a separate path, so apply the right response strategy when your endpoint sends a prebuilt response. [FastAPI response model](https://fastapi.tiangolo.com/tutorial/response-model/)

## Read the OpenAPI document as a client would

FastAPI combines route metadata with JSON Schema produced for its Pydantic types. In the document served at `/openapi.json`, `paths["/books"]["post"]` points to the input model for the request body and the output model for the 201 response. Resolve those references under `components.schemas` to inspect their field rules. The schema includes `minLength` and required field names. The whitespace and UTF-8 checks are described as text and enforced by the runtime validator. Read both the schema and the validation behavior when designing a client. [FastAPI OpenAPI reference](https://fastapi.tiangolo.com/reference/fastapi/#fastapi.FastAPI.openapi)

Follow the [FastAPI setup](23-route-registration-and-dispatch.md#setup) and run [probe_models.py](../../code/part-6-fastapi/24-pydantic-validation-and-openapi/probe_models.py) from the repository root. It exercises direct Pydantic validation, both HTTP boundaries, and the generated schema in-process.

```sh
python code/part-6-fastapi/24-pydantic-validation-and-openapi/probe_models.py
```

```text
lax int: 12
strict int error: int_type
strict Python date error: date_type
strict JSON date: 1815-12-23 date
created: 201 {'isbn': '9780141439587', 'title': ' Emma ', 'author': 'Jane Austen'}
invalid fields: 422 [(['body', 'isbn'], 'string_type'), (['body', 'title'], 'value_error')]
malformed JSON: 422 json_invalid
invalid Unicode and non-finite input: 422 without raw input
invalid outgoing result: ('response', 'author')
OpenAPI version: 3.1.0
request model: #/components/schemas/BookInput
201 model: #/components/schemas/BookOutput
documented response codes: ['201', '422']
required input: ['isbn', 'title', 'author']
title constraint: 1
output fields: ['author', 'isbn', 'title']
client sees invalid outgoing result: 500
```

This example simulates a successful create operation to expose response conversion. The persistence lesson adds the transaction that makes 201 represent a stored record.

## Worked variations · Move the fault across a boundary

Change a single stage of the successful path and predict whether `create_book` should get called. The probe distinguishes these outcomes using the response or exception location.

| What changes | What the probe observes | Why |
| --- | --- | --- |
| The document is cut off at `{"title":` | 422, `json_invalid` | The decoder cannot produce a Python value for Pydantic. |
| The document is valid, with a number for ISBN and a blank title | 422 with two errors under `body` | The dictionary reaches the model. Strict string validation rejects the number, and the custom validator rejects the whitespace-only string. |
| The server's diagnostic endpoint returns a book without an author | `ResponseValidationError` inside the transport, or 500 at the HTTP boundary | The response contract has been broken after endpoint execution. |

The raw JSON date in the Pydantic-only probe is a variation at an earlier stage. It goes straight from JSON to Pydantic, while the HTTP test first invokes the framework's JSON decoder. The two paths need not give Pydantic the same representation.

## Recap

- Keep JSON decoding, field validation, endpoint invocation, and output serialization distinct when interpreting errors.
- Check the actual validator entry point when strict behavior differs between raw JSON and Python values.
- Use the public response model and generated schema to verify what clients may expect. Test custom rules and server error paths separately.

## Check your understanding

Your HTTP client sends a valid string ISBN and a title consisting entirely of spaces. It checks the generated schema and sees only a minimum length of one. Why can the server still return 422, and could this request reach an audit insert in lesson 25's write path if the same input model is used?

<details>
<summary>Answer</summary>

The schema records the length constraint, while the runtime validator also checks content after inspecting whitespace. The value fails while FastAPI prepares the endpoint arguments, so the endpoint and any insert it performs are skipped. Keep the custom behavior in a contract test even when you also check the schema.

</details>
