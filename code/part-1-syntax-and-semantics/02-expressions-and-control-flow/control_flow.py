class Status:
    RETURNED = "returned"


class Book:
    __match_args__ = ("title",)

    def __init__(self, title):
        self.title = title


def classify(item):
    match item:
        case {"title": str(title), **metadata} if title:
            return f"mapping {title} with {sorted(metadata)}"
        case ["book", str(title), *rest] as row:
            return f"sequence {title} with tail {rest}; length {len(row)}"
        case Book("Dune"):
            return "Dune instance"
        case Status.RETURNED:
            return "qualified value pattern"
        case Book(title=title):
            return f"book keyword pattern: {title}"
        case (True | None):
            return "special value"
        case _:
            return "other"


def search(items):
    for item in items:
        if not item:
            continue
        if item == "Dune":
            print("found:", item)
            break
    else:
        print("search exhausted")


def main():
    state = "pending"
    if state == "new":
        pass
    elif state == "pending":
        state = "ready"
    else:
        state = "unknown"
    assert state == "ready", f"unexpected state {state}"
    print("state:", state)

    search(["", "Emma", "Dune"])
    search(["", "Emma"])

    remaining = 2
    while remaining:
        print("remaining:", remaining)
        remaining -= 1
    else:
        print("condition ended the while loop")

    for item in [
        {"title": "Emma", "year": 1815},
        ["book", "Kindred", 1979],
        Book("Dune"),
        Book("Beloved"),
        Status.RETURNED,
        True,
        42,
    ]:
        print(classify(item))


if __name__ == "__main__":
    main()
