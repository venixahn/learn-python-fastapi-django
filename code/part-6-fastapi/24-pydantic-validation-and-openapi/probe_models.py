import asyncio
from datetime import date

from fastapi.exceptions import ResponseValidationError
import httpx
from pydantic import TypeAdapter, ValidationError

from book_models import app


def show_validation_modes():
    integer = TypeAdapter(int)
    print("lax int:", repr(integer.validate_python("12")))

    try:
        integer.validate_python("12", strict=True)
    except ValidationError as error:
        print("strict int error:", error.errors()[0]["type"])

    publication_date = TypeAdapter(date)
    try:
        publication_date.validate_python("1815-12-23", strict=True)
    except ValidationError as error:
        print("strict Python date error:", error.errors()[0]["type"])

    parsed = publication_date.validate_json('"1815-12-23"', strict=True)
    print("strict JSON date:", parsed.isoformat(), type(parsed).__name__)


def show_schema(document):
    operation = document["paths"]["/books"]["post"]
    input_schema = operation["requestBody"]["content"]["application/json"]["schema"]
    output_schema = operation["responses"]["201"]["content"]["application/json"]["schema"]
    schemas = document["components"]["schemas"]
    print("OpenAPI version:", document["openapi"])
    print("request model:", input_schema["$ref"])
    print("201 model:", output_schema["$ref"])
    print("documented response codes:", sorted(operation["responses"]))
    print("required input:", schemas["BookInput"]["required"])
    print("title constraint:", schemas["BookInput"]["properties"]["title"]["minLength"])
    print("output fields:", sorted(schemas["BookOutput"]["properties"]))
    assert schemas["BookInput"]["required"] == ["isbn", "title", "author"]
    assert "internal_shelf_code" not in schemas["BookOutput"]["properties"]


async def show_http_contract():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        book = {"isbn": "9780141439587", "title": " Emma ", "author": "Jane Austen"}
        response = await client.post("/books", json={**book, "private_note": "ignored"})
        print("created:", response.status_code, response.json())
        assert response.status_code == 201
        assert response.json() == book

        invalid = await client.post("/books", json={**book, "title": " ", "isbn": 123})
        details = [(error["loc"], error["type"]) for error in invalid.json()["detail"]]
        print("invalid fields:", invalid.status_code, details)
        assert invalid.status_code == 422
        assert details == [(["body", "isbn"], "string_type"), (["body", "title"], "value_error")]

        malformed = await client.post(
            "/books", content=b'{"title":', headers={"content-type": "application/json"}
        )
        print("malformed JSON:", malformed.status_code, malformed.json()["detail"][0]["type"])
        assert malformed.status_code == 422

        for invalid_title in (b'"\\ud800"', b"NaN"):
            unfit_text = await client.post(
                "/books",
                content=b'{"isbn":"example","title":' + invalid_title + b',"author":"Reader"}',
                headers={"content-type": "application/json"},
            )
            detail, = unfit_text.json()["detail"]
            assert unfit_text.status_code == 422 and detail["loc"] == ["body", "title"]
            assert set(detail) == {"loc", "msg", "type"}
        print("invalid Unicode and non-finite input: 422 without raw input")

        try:
            await client.get("/demo/bad-response")
        except ResponseValidationError as error:
            print("invalid outgoing result:", error.errors()[0]["loc"])
        else:
            raise AssertionError("missing output field should fail response validation")

        schema = await client.get("/openapi.json")
        assert schema.status_code == 200
        show_schema(schema.json())

    # Expose the actual server response instead of surfacing app exceptions in the client.
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/demo/bad-response")
        print("client sees invalid outgoing result:", response.status_code)
        assert response.status_code == 500


def main():
    show_validation_modes()
    asyncio.run(show_http_contract())


if __name__ == "__main__":
    main()
