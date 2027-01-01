from typing import Annotated

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def validate_text(value):
    if not value.strip():
        raise ValueError("must contain a non-whitespace character")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("must be encodable as UTF-8") from None
    return value


BookText = Annotated[
    str,
    Field(min_length=1, description="Nonblank UTF-8 text. Accepted text is stored as supplied."),
    AfterValidator(validate_text),
]


class BookInput(BaseModel):
    model_config = ConfigDict(strict=True)
    isbn: BookText
    title: BookText
    author: BookText


class BookOutput(BaseModel):
    model_config = ConfigDict(strict=True)
    isbn: BookText
    title: BookText
    author: BookText


app = FastAPI(title="Reading List")


@app.exception_handler(RequestValidationError)
async def report_request_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    details = [
        {key: item[key] for key in ("loc", "msg", "type")}
        for item in error.errors()
    ]
    return JSONResponse({"detail": details}, status_code=422)


@app.post("/books", response_model=BookOutput, status_code=status.HTTP_201_CREATED)
async def create_book(book: BookInput) -> dict[str, object]:
    return {**book.model_dump(), "internal_shelf_code": "reference:A"}


@app.get("/demo/bad-response", response_model=BookOutput, include_in_schema=False)
async def bad_response() -> dict[str, object]:
    return {"isbn": "9780141439587", "title": "Emma"}
