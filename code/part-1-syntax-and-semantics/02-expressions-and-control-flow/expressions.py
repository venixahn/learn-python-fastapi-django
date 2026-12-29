def observed(label, value):
    print("evaluated:", label)
    return value


class ShowKey:
    def __getitem__(self, key):
        return key


def main():
    print("arithmetic:", 7 + 2 * 3, (7 + 2) * 3, 7 / 2, -7 // 2, -7 % 2, -2**2)
    print(
        "bits:",
        ~0b0011,
        0b0011 << 2,
        0b1100 >> 2,
        0b1100 & 0b1010,
        0b1100 | 0b1010,
        0b1100 ^ 0b1010,
    )

    empty = []
    print("boolean:", empty and observed("right of and", 0), empty or "default", not empty)
    print("conditional:", "items" if empty else "empty")
    print("chained:", 0 < observed("middle", 3) < 5)

    books = ["Dune", "Emma", "Kindred", "Beloved"]
    print("access:", books[-1], books[1:-1], books[::-2], "Emma" in books)
    lookup = ShowKey()
    coordinates = (1, 2)
    print("subscript keys:", lookup[1, 2], lookup[*coordinates], lookup[1:, 2])
    print("comparison:", "Sula" not in books, books[0] != books[1], books[0] >= books[1])
    print("identity:", books is not empty)
    print("displays:", [*books[:2], "Sula"], {"owned": 0, **{"owned": 2}}, (3,), {3})
    print("calls:", str.upper(books[0]), pow(*[2, 3]), round(**{"number": 2.7}))

    short = [book for book in books if (size := len(book)) <= 4]
    by_length = {book: len(book) for book in books}
    initials = {book[0] for book in books}
    lazy = (book.upper() for book in books)
    print("comprehensions:", short, size, by_length, sorted(initials))
    print("generator expression:", next(lazy), next(lazy))

    try:
        [1, 2] @ [3, 4]
    except TypeError as error:
        print("matrix multiplication:", error)


if __name__ == "__main__":
    main()
