# 24 — Pydantic, validation, and OpenAPI

[Roadmap](../ROADMAP.md) · [Previous · 23 — Route registration and dispatch](23-route-registration-and-dispatch.md) · [Next · 25 — Dependencies, lifespan, and persistence](25-dependencies-lifespan-and-persistence.md)

**Goal.** Trace how a JSON request becomes typed Python data and how response validation shapes the JSON clients receive.

A client posting a reading-list record crosses two different boundaries. The input model checks the request before FastAPI calls the endpoint. The output model checks and serializes the returned value before the response goes back over ASGI.

## Decode JSON, then validate the decoded value

In [book_models.py](../../code/part-6-fastapi/24-pydantic-validation-and-openapi/book_models.py), `book: BookInput` tells FastAPI to read the body. In the tested version, FastAPI's request handler reads the body and decodes JSON using Starlette's `Request.json()`. Its input resolution then validates the decoded Python value against the Pydantic model. A malformed JSON document fails before model validation. The example keeps FastAPI's 422 convention for both cases, with different error types and locations. Lesson 22's hand-built app chose 400 for malformed JSON. [FastAPI request body](https://fastapi.tiangolo.com/tutorial/body/) · [FastAPI 0.128.0 request handler source](https://github.com/fastapi/fastapi/blob/0.128.0/fastapi/routing.py#L248)

The example's `RequestValidationError` handler returns the location, message, and type. Returning raw error inputs can echo client data or fail during JSON encoding. The probe sends two values Python's decoder can represent but this endpoint rejects, an escaped unpaired surrogate and a non-finite number. Both produce a printable 422 response.

The model takes the same `isbn`, `title`, and `author` fields used by the importer. `ConfigDict(strict=True)` asks Pydantic to enforce the declared Python types without conversions such as accepting bytes for strings. `Field(min_length=1)` adds an expressible length constraint. The custom `AfterValidator` additionally checks for non-whitespace content and valid UTF-8 text after the string check. The validator preserves the accepted value in full, so `" Emma "` returns with its spaces. Extra input fields are ignored by the model's default configuration.

## Strict input depends on the entry point

By default Pydantic can coerce some inputs. In isolation, `TypeAdapter(int).validate_python("12")` produces the integer twelve. Passing `strict=True` makes the same call fail. Check the conversion rules of each type when accepting input from outside your program.

Strict validation can differ between a Python value and raw JSON. JSON lacks a native date type. In the example, direct strict `validate_json` accepts an ISO date string for `date`, while direct strict `validate_python` rejects the equivalent Python string. FastAPI's JSON body path in this lesson decodes JSON before Pydantic validates the result. A result from `validate_json` alone therefore does not establish how an HTTP field behaves. [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)

## Treat the response model as a separate contract

The endpoint returns an ordinary dictionary containing the three book fields and an extra `internal_shelf_code`. The decorator sets `response_model=BookOutput`. FastAPI uses that model when validating and serializing the returned dictionary. Only fields declared by the model reach the client here. The endpoint's `dict[str, object]` return annotation remains useful to Python tooling, while the explicitly supplied response model controls the HTTP schema.

The diagnostic endpoint returns an incomplete dictionary with no `author`. FastAPI raises `ResponseValidationError`, since the server has broken its own response contract. The first test transport exposes that exception for inspection. A transport configured to return the error response gives the client 500. An explicitly returned framework `Response` follows a separate path, so apply the right response strategy when your endpoint sends a prebuilt response. [FastAPI response model](https://fastapi.tiangolo.com/tutorial/response-model/)

## Read the OpenAPI document as a client would

FastAPI combines route metadata with JSON Schema produced for its Pydantic types. In the document served at `/openapi.json`, `paths["/books"]["post"]` points to the input model for the request body and the output model for the 201 response. Resolve those references under `components.schemas` to inspect their field rules. The schema includes `minLength` and required field names. The whitespace and UTF-8 checks are described as text and enforced by the runtime validator. Read both the schema and the validation behavior when designing a client. [FastAPI OpenAPI reference](https://fastapi.tiangolo.com/reference/fastapi/#fastapi.FastAPI.openapi)

Follow the [Part 6 setup](../ROADMAP.md#part-6--fastapi-in-depth) and run [probe_models.py](../../code/part-6-fastapi/24-pydantic-validation-and-openapi/probe_models.py) from the repository root. It exercises direct Pydantic validation, both HTTP boundaries, and the generated schema in-process.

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

## Recap

- Keep JSON decoding, field validation, endpoint invocation, and output serialization distinct when interpreting errors.
- Check the actual validator entry point when strict behavior differs between raw JSON and Python values.
- Use the public response model and generated schema to verify what clients may expect. Test custom rules and server error paths separately.
