import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from reading_storage import DuplicateBook, ReadingRepository


FIXTURE_IDENTITIES = {"fixture-alice": "alice", "fixture-bob": "bob"}
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Public fixture strings for local course exercises.",
)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers=None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.headers = headers


class Book(BaseModel):
    isbn: str
    title: str
    author: str

    @field_validator("isbn", "title", "author")
    @classmethod
    def nonblank_utf8(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must be a nonblank string")
        value.encode("utf-8")
        return value


class ValidationDetail(BaseModel):
    location: list[str | int]
    type: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ValidationDetail] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


def current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> str:
    actor = FIXTURE_IDENTITIES.get(credentials.credentials) if credentials else None
    if actor is None:
        raise ApiError(
            401, "authentication_required", "A valid fixture bearer token is required.",
            {"WWW-Authenticate": "Bearer"},
        )
    return actor


def get_repository(request: Request) -> ReadingRepository:
    return request.app.state.repository


Actor = Annotated[str, Depends(current_actor)]
Repository = Annotated[ReadingRepository, Depends(get_repository)]


def error_response(status, code, message, *, headers=None, details=None) -> JSONResponse:
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status, headers=headers)


def create_app(database_path: str | Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        repository = ReadingRepository(database_path)
        await run_in_threadpool(repository.initialize)
        app.state.repository = repository
        yield

    app = FastAPI(lifespan=lifespan, responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Request validation failed"},
        500: {"model": ErrorResponse, "description": "Database operation failed"},
    })

    @app.exception_handler(ApiError)
    async def api_error(request: Request, error: ApiError):
        return error_response(error.status, error.code, str(error), headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        details = [
            {"location": list(item["loc"]), "type": item["type"]}
            for item in error.errors()
        ]
        return error_response(422, "invalid_request", "Request validation failed.", details=details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        return error_response(
            error.status_code, "http_error", str(error.detail), headers=error.headers,
        )

    @app.exception_handler(sqlite3.Error)
    async def database_error(request: Request, error: sqlite3.Error):
        return error_response(500, "database_error", "The database operation failed.")

    @app.get("/books", response_model=list[Book])
    def list_books(actor: Actor, repository: Repository):
        return repository.list_visible(actor)

    @app.post("/books", status_code=201, response_model=Book, responses={
        409: {"model": ErrorResponse, "description": "ISBN unavailable"},
    })
    def add_book(book: Book, actor: Actor, repository: Repository):
        try:
            repository.add(book.model_dump(), actor)
        except DuplicateBook as error:
            raise ApiError(409, "isbn_conflict", "That ISBN is unavailable.") from error
        return book

    @app.get("/book", response_model=Book, responses={
        404: {"model": ErrorResponse, "description": "Book not found"},
    })
    def get_book(isbn: str, actor: Actor, repository: Repository):
        book = repository.find_visible(isbn, actor)
        if book is None:
            raise ApiError(404, "book_not_found", "Book not found.")
        return book

    return app
