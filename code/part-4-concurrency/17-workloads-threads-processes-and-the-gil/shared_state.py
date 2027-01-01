from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock


def count(use_lock):
    value = 0
    halfway = Barrier(2)
    lock = Lock()

    def increment():
        nonlocal value
        if use_lock:
            with lock:
                snapshot = value
                value = snapshot + 1
        else:
            snapshot = value
            halfway.wait(timeout=5)
            value = snapshot + 1

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(increment)
        second = pool.submit(increment)
        first.result()
        second.result()
    return value


def main():
    print("Expected increments:", 2)
    print("Coordinated lost update:", count(use_lock=False))
    print("Lock across read and write:", count(use_lock=True))


if __name__ == "__main__":
    main()
