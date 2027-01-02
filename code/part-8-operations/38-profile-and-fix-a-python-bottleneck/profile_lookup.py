import cProfile
import pstats
from dataclasses import dataclass
from statistics import median
from time import perf_counter


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str


def scan(books, isbn):
    for book in books:
        if book.isbn == isbn:
            return book
    return None


def scan_batch(books, requests):
    return [scan(books, isbn) for isbn in requests]


def index_batch(books, requests):
    by_isbn = {}
    for book in books:
        by_isbn.setdefault(book.isbn, book)
    return [by_isbn.get(isbn) for isbn in requests]


def profile(operation, *args):
    profiler = cProfile.Profile()
    result = profiler.runcall(operation, *args)
    stats = pstats.Stats(profiler)
    functions = [
        (name, calls, elapsed)
        for (filename, _, name), (_, calls, elapsed, _, _) in stats.stats.items()
        if filename == __file__
    ]
    function, calls, elapsed = max(functions, key=lambda record: record[2])
    return result, function, calls, elapsed


def measure(operation, *args):
    samples = []
    for _ in range(5):
        started = perf_counter()
        operation(*args)
        samples.append(perf_counter() - started)
    return median(samples)


def main():
    books = [Book(f"key/{number}", f"Book {number}") for number in range(6_000)]
    books.append(Book("key/0", "A later duplicate"))
    requests = [f"key/{number % 6_001}" for number in range(4_500, 7_500)]
    requests.append("key/0")

    before, old_hot, old_calls, old_profile_time = profile(scan_batch, books, requests)
    after, new_hot, new_calls, new_profile_time = profile(index_batch, books, requests)
    assert before == after
    assert before[-1] == books[0]
    print(f"Workload: {len(books)} records, {len(requests)} lookups")
    print("Results equal; misses:", before.count(None))
    print(f"Scan hottest lab function: {old_hot}, {old_calls} calls, {old_profile_time * 1000:.2f} ms self")
    print(f"Index hottest lab function: {new_hot}, {new_calls} calls, {new_profile_time * 1000:.2f} ms self")

    scan_median = measure(scan_batch, books, requests)
    index_median = measure(index_batch, books, requests)
    print(f"Median outside profiler: scan {scan_median * 1000:.2f} ms, index {index_median * 1000:.2f} ms")


if __name__ == "__main__":
    main()
