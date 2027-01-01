import asyncio
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass


@dataclass
class FetchReport:
    records: list[dict[str, str]]
    blocked_puts: int


@asynccontextmanager
async def connection(host, port):
    reader, writer = await asyncio.open_connection(host, port)
    try:
        yield reader, writer
    finally:
        writer.close()
        await writer.wait_closed()


async def fetch_record(host, port, key, timeout):
    if not key or not key.isascii() or "\n" in key or "\r" in key:
        raise ValueError("request key must be nonempty ASCII on one line")
    async with asyncio.timeout(timeout):
        async with connection(host, port) as (reader, writer):
            writer.write(key.encode("ascii") + b"\n")
            await writer.drain()
            line = await reader.readline()
    if not line.endswith(b"\n"):
        raise ValueError(f"{key}: incomplete reply")
    record = json.loads(line)
    fields = ("isbn", "title", "author")
    if not isinstance(record, dict) or any(
        not isinstance(record.get(field), str) or not record[field].strip()
        for field in fields
    ):
        raise ValueError(f"{key}: invalid reading-list record")
    return {field: record[field] for field in fields}


async def fetch_many(host, port, keys, *, concurrency=2, queue_size=1, timeout=2):
    if concurrency < 1 or queue_size < 1:
        raise ValueError("concurrency and queue_size must be positive")
    pending = asyncio.Queue(maxsize=queue_size)
    results = {}
    blocked_puts = 0

    async def produce():
        nonlocal blocked_puts
        for index, key in enumerate(keys):
            # No task switch occurs between the size check and reaching put.
            if pending.full():
                blocked_puts += 1
            await pending.put((index, key))
        for _ in range(concurrency):
            await pending.put(None)

    async def worker():
        while (job := await pending.get()) is not None:
            index, key = job
            results[index] = await fetch_record(host, port, key, timeout)

    async with asyncio.TaskGroup() as group:
        group.create_task(produce())
        for _ in range(concurrency):
            group.create_task(worker())

    return FetchReport([record for _, record in sorted(results.items())], blocked_puts)
