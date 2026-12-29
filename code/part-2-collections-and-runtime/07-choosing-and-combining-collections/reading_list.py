from collections import Counter, defaultdict
from dataclasses import dataclass
from heapq import heapify, heappop


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str
    author: str
    tags: tuple[str, ...]
    priority: int


def first_by_isbn(records):
    index = {}
    for record in records:
        index.setdefault(record.isbn, record)
    return index


def main():
    incoming = (
        Book("9780140449136", "The Odyssey", "Homer", ("classics", "translation"), 2),
        Book("9780141439518", "Pride and Prejudice", "Jane Austen", ("classics",), 1),
        Book("9780140449136", "Duplicate import", "Homer", ("duplicate",), 0),
        Book("9780141439587", "Emma", "Jane Austen", ("classics", "reread"), 1),
    )

    by_isbn = first_by_isbn(incoming)
    last_by_isbn = {book.isbn: book for book in incoming}
    print("First record per ISBN:", [book.title for book in by_isbn.values()])
    print("Last record per ISBN:", [book.title for book in last_by_isbn.values()])

    by_author = defaultdict(list)
    tag_counts = Counter()
    for book in by_isbn.values():
        by_author[book.author].append(book.title)
        tag_counts.update(book.tags)
    print("Austen's books:", by_author["Jane Austen"])
    print("Unknown author:", by_author.get("Unknown"))
    print("Unknown author was inserted:", "Unknown" in by_author)
    print("Top tags:", tag_counts.most_common(2))
    print("Missing tag count:", tag_counts["unknown"])
    print("Missing tag was inserted:", "unknown" in tag_counts)

    queue = [
        (book.priority, index, book)
        for index, book in enumerate(by_isbn.values())
    ]
    heapify(queue)
    priority_order = []
    while queue:
        _, _, book = heappop(queue)
        priority_order.append(book.title)
    print("Priority order with stable ties:", priority_order)
    print("Import order remains:", [book.title for book in by_isbn.values()])


if __name__ == "__main__":
    main()
