import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Annotated, Protocol, get_type_hints


type NonBlank = Annotated[str, "nonblank"]


@dataclass(frozen=True)
class Book:
    isbn: NonBlank
    title: NonBlank


class HasISBN(Protocol):
    @property
    def isbn(self) -> str: ...


def unique_by_isbn[T: HasISBN](items: Iterable[T]) -> Iterator[T]:
    seen: set[str] = set()
    for item in items:
        if item.isbn not in seen:
            seen.add(item.isbn)
            yield item


def required_string(data: dict[str, object], name: str) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonblank string")
    return value


def decode_book(raw: str) -> Book:
    value: object = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return Book(required_string(value, "isbn"), required_string(value, "title"))


def main() -> None:
    raw = '{"isbn":"id-1","title":"The Odyssey"}'
    records = unique_by_isbn([decode_book(raw), decode_book(raw)])
    print("deduplicated:", [record.title for record in records])

    hints = get_type_hints(Book, include_extras=True)
    print("alias:", hints["title"].__name__)
    print("metadata:", NonBlank.__value__.__metadata__)
    print("direct construction:", repr(Book("", "").title))
    try:
        decode_book('{"isbn":"id-2","title":42}')
    except ValueError as error:
        print("boundary rejected:", error)


if __name__ == "__main__":
    main()
