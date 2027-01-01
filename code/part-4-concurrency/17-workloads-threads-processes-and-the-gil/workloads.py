import multiprocessing as mp
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from time import perf_counter, sleep


def wait_for_io(index):
    # Simulate latency without depending on a filesystem or a server.
    sleep(0.12)
    return index


def calculate(index):
    total = 0
    for value in range(700_000):
        total += (value + index) % 97
    return total


def measure(pool, work, inputs):
    start = perf_counter()
    if pool is None:
        result = list(map(work, inputs))
    else:
        result = list(pool.map(work, inputs))
    return result, perf_counter() - start


def main():
    print(f"{sys.implementation.name} {sys.version.split()[0]}; GIL enabled: {sys._is_gil_enabled()}")
    print("Platform default start method:", mp.get_context().get_start_method())
    context = mp.get_context("spawn")
    inputs = range(8)
    with (
        ThreadPoolExecutor(max_workers=4) as threads,
        ProcessPoolExecutor(max_workers=4, mp_context=context) as processes,
    ):
        print("Workload       sequential    threads  processes")
        for name, work in (("waiting", wait_for_io), ("calculation", calculate)):
            expected, sequential_time = measure(None, work, inputs)
            threaded, thread_time = measure(threads, work, inputs)
            processed, process_time = measure(processes, work, inputs)
            assert expected == threaded == processed
            print(f"{name:<12} {sequential_time:>10.3f}s {thread_time:>9.3f}s {process_time:>9.3f}s")


if __name__ == "__main__":
    main()
