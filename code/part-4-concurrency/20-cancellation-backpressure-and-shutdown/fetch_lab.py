import asyncio
import json
from argparse import ArgumentParser
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fetch_records import fetch_many


RECORDS = {
    "python": {"isbn": "9781492056355", "title": "Fluent Python", "author": "Luciano Ramalho"},
    "odyssey": {"isbn": "9780140449136", "title": "The Odyssey", "author": "Homer"},
    "emma": {"isbn": "9780141439587", "title": "Emma", "author": "Jane Austen"},
}


@dataclass
class ServerState:
    waiting: asyncio.Event = field(default_factory=asyncio.Event)
    peer_closed: asyncio.Event = field(default_factory=asyncio.Event)
    active: int = 0
    peak: int = 0


@asynccontextmanager
async def local_server():
    state = ServerState()

    async def handle(reader, writer):
        state.active += 1
        state.peak = max(state.active, state.peak)
        try:
            key = (await reader.readline()).decode("ascii").strip()
            if key == "wait":
                state.waiting.set()
                if await reader.read() == b"":
                    state.peer_closed.set()
            else:
                if key == "bad":
                    await state.waiting.wait()
                reply = RECORDS.get(key, {})
                writer.write(json.dumps(reply).encode("ascii") + b"\n")
                await writer.drain()
        finally:
            state.active -= 1
            writer.close()
            await writer.wait_closed()

    live_handlers = set()
    async with asyncio.TaskGroup() as handlers:
        def accept(reader, writer):
            task = handlers.create_task(handle(reader, writer))
            live_handlers.add(task)
            task.add_done_callback(live_handlers.discard)

        server = await asyncio.start_server(accept, "127.0.0.1", 0)
        async with server:
            try:
                yield server.sockets[0].getsockname()[1], state
            finally:
                server.close()
                server.close_clients()
                for task in live_handlers:
                    task.cancel()


async def demonstrate(output=None):
    async with asyncio.timeout(5):
        async with local_server() as (port, state):
            report = await fetch_many(
                "127.0.0.1", port, ["python", "odyssey", "emma"], queue_size=1
            )
            print("Records in input order:", [book["title"] for book in report.records])
            print("Producer hit a full queue:", report.blocked_puts > 0)
            print("Peak connections within limit:", state.peak <= 2)
            if output is not None:
                output.write_text(
                    "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in report.records),
                    encoding="utf-8",
                )

        async with local_server() as (port, state):
            try:
                await fetch_many("127.0.0.1", port, ["wait", "bad"])
            except* ValueError as errors:
                print("Task group error:", errors.exceptions[0])
            await state.peer_closed.wait()
            print("Cancelled sibling closed its connection:", state.peer_closed.is_set())


def main():
    parser = ArgumentParser(description="Run the local asynchronous reading-list fetch lab.")
    parser.add_argument("--output", type=Path, help="Write fetched records to this JSON Lines file.")
    args = parser.parse_args()
    asyncio.run(demonstrate(args.output))


if __name__ == "__main__":
    main()
