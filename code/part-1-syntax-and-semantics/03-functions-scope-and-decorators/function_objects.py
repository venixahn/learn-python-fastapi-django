import inspect
from functools import wraps


calls = 0


def count_calls(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        global calls
        calls += 1
        return function(*args, **kwargs)

    return wrapped


@count_calls
def register(isbn, /, title="Untitled", *tags, owner, **fields):
    return isbn, title, tags, owner, fields


def tag_with_shared_default(tag, tags=[]):
    tags.append(tag)
    return list(tags)


def make_counter(start):
    count = start

    def advance():
        nonlocal count
        count += 1
        return count

    return advance


def deferred(book: CatalogEntry) -> CatalogEntry:
    return book


class CatalogEntry:
    pass


def label(title, *, published):
    return f"{title} ({published})"


def main():
    print("signature:", inspect.signature(register))
    print("bound:", register("978-000", "Dune", "fiction", owner="Ada", year=1965))
    print("decorator calls:", calls)
    print("bare star:", label("Dune", published=1965))
    print("shared default:", tag_with_shared_default("fiction"), tag_with_shared_default("history"))

    first = make_counter(0)
    second = make_counter(100)
    print("independent closure cells:", first(), first(), second())

    late = [lambda: number for number in range(3)]
    captured = [lambda number=number: number for number in range(3)]
    print("closures:", [function() for function in late], [function() for function in captured])

    print("deferred annotation resolved:", deferred.__annotations__["book"] is CatalogEntry)
    print("annotations don't validate:", deferred("a string"))


if __name__ == "__main__":
    main()
