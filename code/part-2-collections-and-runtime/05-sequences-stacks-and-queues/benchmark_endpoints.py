from collections import deque
from statistics import median
from timeit import repeat


def measure(items, statement, operations):
    samples = repeat(
        statement,
        globals={"items": items},
        number=operations,
        repeat=5,
    )
    return median(samples) * 1_000_000_000 / operations


def main():
    operations = 30_000
    cases = (
        ("right -> right", "items.append(items.pop())", "items.append(items.pop())"),
        ("left -> right", "items.append(items.pop(0))", "items.append(items.popleft())"),
        ("right -> left", "items.insert(0, items.pop())", "items.appendleft(items.pop())"),
    )
    print("Median nanoseconds per pop-and-insert pair")
    print(f"{'size':>6}  {'movement':<14}  {'list':>9}  {'deque':>9}")
    for size in (128, 16_384):
        for movement, list_statement, deque_statement in cases:
            list_time = measure(list(range(size)), list_statement, operations)
            deque_time = measure(deque(range(size)), deque_statement, operations)
            print(f"{size:6}  {movement:<14}  {list_time:9.0f}  {deque_time:9.0f}")


if __name__ == "__main__":
    main()
