import asyncio
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx
from anyio.to_thread import current_default_thread_limiter
from fastapi import FastAPI


async def probe_worker_limit(token_count):
    app = FastAPI()
    entered = {name: threading.Event() for name in ("first", "second")}
    release = threading.Event()
    submitted = {}
    limiter = current_default_thread_limiter()

    @app.get("/work/{name}")
    def work(name):
        entry_delay = perf_counter() - submitted[name]
        entered[name].set()
        if not release.wait(3):
            raise RuntimeError("experiment did not release the worker")
        return {"entry_delay_ms": entry_delay * 1000}

    @app.get("/status")
    async def status():
        return {"ready": True}

    transport = httpx.ASGITransport(app=app)
    previous_limit = limiter.total_tokens
    limiter.total_tokens = token_count

    async def request(client, name):
        submitted[name] = perf_counter()
        return (await client.get(f"/work/{name}")).raise_for_status().json()

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
                try:
                    tasks.create_task(request(client, "first"))
                    if not await asyncio.to_thread(entered["first"].wait, 2):
                        raise RuntimeError("first request did not enter its worker")
                    second = tasks.create_task(request(client, "second"))
                    while not entered["second"].is_set() and not limiter.statistics().tasks_waiting:
                        await asyncio.sleep(0.001)
                    queued = limiter.statistics().tasks_waiting > 0
                    ready = (await client.get("/status")).raise_for_status().json()["ready"]
                    await asyncio.sleep(0.06)
                finally:
                    release.set()
            print(
                f"Worker tokens: {token_count}; second queued: {queued}; async peer ready: {ready}; "
                f"second entry delay: {second.result()['entry_delay_ms']:.1f} ms"
            )
    finally:
        limiter.total_tokens = previous_limit


def probe_sqlite_lock():
    with TemporaryDirectory() as scratch:
        database = Path(scratch) / "reading.sqlite3"
        with (
            closing(sqlite3.connect(database, autocommit=True)) as first,
            closing(sqlite3.connect(database, autocommit=True, timeout=0.05)) as second,
        ):
            first.execute("CREATE TABLE books (isbn TEXT PRIMARY KEY)")
            first.execute("BEGIN IMMEDIATE")
            start = perf_counter()
            try:
                second.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                    raise
                elapsed_ms = (perf_counter() - start) * 1000
                print(f"Second write transaction: {error.sqlite_errorname} after {elapsed_ms:.1f} ms")
            else:
                raise RuntimeError("second write started while the first transaction held the lock")
            finally:
                first.execute("ROLLBACK")
            second.execute("BEGIN IMMEDIATE")
            second.execute("INSERT INTO books VALUES (?)", ("example-isbn",))
            second.execute("COMMIT")
            print("Write after releasing lock:", second.execute("SELECT COUNT(*) FROM books").fetchone()[0])


async def demonstrate():
    await probe_worker_limit(1)
    await probe_worker_limit(2)


def main():
    asyncio.run(demonstrate())
    probe_sqlite_lock()


if __name__ == "__main__":
    main()
