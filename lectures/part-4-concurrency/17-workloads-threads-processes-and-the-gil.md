# 17 — Workloads, threads, processes, and the GIL

[Roadmap](../ROADMAP.md) · [Previous · 16 — Testing, tooling, and releases](../part-3-python-projects/16-testing-tooling-and-releases.md) · [Next · 18 — Coroutines, awaitables, tasks, and futures](18-coroutines-awaitables-tasks-and-futures.md)

**Goal.** Choose a concurrency model by measuring what a workload waits for and identifying which state it shares.

Two workers each increment a counter once. The program finishes and reports one increment. If the GIL controls who executes Python code, how could both workers lose track of an update? Begin by tracing when each worker reads the counter, then use the same idea of independent work to compare executor timings.

## Waiting and computing make different demands

A concurrent program can keep several operations in progress. Parallel execution means some of those operations are actually running at the same time. A program can benefit from concurrency on one CPU core when it uses time spent waiting on one operation to advance another.

| Model | Where work runs | Cost to look for |
| --- | --- | --- |
| Sequential | One call finishes before the next starts | Straightforward ownership, with waiting and computation serialized |
| Thread pool | Several OS threads in one process, with access to shared objects | Coordination around shared state and contention |
| Process pool | Several independent interpreters in separate processes | Startup, serialization, interprocess communication, memory |

A GIL-enabled CPython interpreter normally lets one thread execute Python bytecode at a time. Blocking I/O operations and some native extensions release the GIL, so threads can overlap waits and can sometimes run native work in parallel. Independent worker processes can execute Python code on multiple cores. A free-threaded CPython build can run Python code in parallel in several threads when its GIL is disabled. That does not make a compound update on shared state safe. From Python 3.13, CPython offers free-threaded builds, and some extensions can re-enable the GIL in such a build. Record both the interpreter and the GIL state before interpreting measurements. [Python free threading](https://docs.python.org/3.14/howto/free-threading-python.html)

## Run a fair comparison

The waiting function uses sleep to simulate a blocking wait, and the calculation spends its time in a pure Python loop. All three paths process the same inputs and check the same results. The pool is reused for calculation, so the first timing includes worker startup and the second measures a warm pool. Repeat with representative work, worker counts, and input sizes before choosing a model for your own application.

With Python 3.14, forkserver is the default on POSIX platforms that support it, such as Linux, with macOS using spawn by default. Windows also uses spawn. The script prints the platform's observed default and explicitly requests spawn for the process pool. Spawn starts a fresh interpreter, so place worker functions at module level and protect the pool startup with the main guard. The child needs to import the module without starting more pools, and work arguments and results need to be serializable across the process boundary. [Python multiprocessing start methods](https://docs.python.org/3.14/library/multiprocessing.html#contexts-and-start-methods) · [ProcessPoolExecutor](https://docs.python.org/3.14/library/concurrent.futures.html#concurrent.futures.ProcessPoolExecutor)

### Worked experiment · Waiting versus computing

Run from the repository root. The timings below are one CPython 3.14.4 run. Available CPU cores, quotas, and machine load affect the result. [workloads.py](../../code/part-4-concurrency/17-workloads-threads-processes-and-the-gil/workloads.py)

```sh
python3 code/part-4-concurrency/17-workloads-threads-processes-and-the-gil/workloads.py
```

```text
cpython 3.14.4; GIL enabled: True
Platform default start method: forkserver
Workload       sequential    threads  processes
waiting           0.961s     0.242s     0.316s
calculation       0.268s     0.257s     0.077s
```

### Compare one row at a time

For the waiting row, the sequential run pays one sleep after another. A thread or process can hand off the CPU during its sleep, so four workers can overlap four waiting operations. Process setup is included in that first timing. For the calculation row, workers spend their time executing Python. The GIL-enabled threads share one interpreter's execution capacity, so there is little change in the observed time. Warm processes have independent interpreters and use the machine's cores in this example.

Separate the observation from the cause. A shorter process timing for this workload says that saved compute time exceeded scheduling and transfer costs in this run. A one-core limit, a tiny calculation, or larger inputs to serialize can change the result.

## Protect the whole update

A read followed by a write is a compound operation. The two workers below each read zero, then meet at a barrier. Each computes and writes one using its own snapshot, so one update is lost. Coordinating their order makes the race reproducible. With a lock around the read and write together, the second thread reads the first thread's new value. Putting the barrier inside that critical section would instead deadlock both workers, because one would wait at the barrier while the other waited for the lock.

The two branches of the experiment change the interval that other threads can observe.

```python
if use_lock:
    with lock:
        snapshot = value
        value = snapshot + 1
else:
    snapshot = value
    halfway.wait(timeout=5)
    value = snapshot + 1
```

| Step | Without the lock | With the lock |
| --- | --- | --- |
| A reads | Reads 0 and waits at the barrier | Acquires the lock and reads 0 |
| B tries to read | Reads 0 and releases the barrier with A | Waits for A to release the lock |
| Writes | Both workers store 1 from their own snapshot | A stores 1. Then B reads 1 and stores 2. |

The barrier deliberately arranges the failing interleaving. It gives a reproducible example of a race whose exact order would otherwise depend on scheduling.

### Worked experiment · A lost update

Run from the repository root. [shared_state.py](../../code/part-4-concurrency/17-workloads-threads-processes-and-the-gil/shared_state.py)

```sh
python3 code/part-4-concurrency/17-workloads-threads-processes-and-the-gil/shared_state.py
```

```text
Expected increments: 2
Coordinated lost update: 1
Lock across read and write: 2
```

## Recap

- Compare identical work and account for startup, waiting, and CPU limits.
- Check the interpreter's GIL state before interpreting CPU-bound thread results.
- Synchronize the whole shared operation that needs to be atomic.

## Check your understanding

A third version puts a lock around only `value = snapshot + 1` while leaving the snapshot read and barrier outside it. Will the final count become two?

<details>
<summary>Answer</summary>

No. Both snapshots already contain zero when the barrier releases. The lock serializes the writes, but each still stores one. The read and write that form the decision must share the same critical section.

</details>
