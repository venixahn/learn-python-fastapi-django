import asyncio
import json
import socket
from contextlib import contextmanager

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse


@contextmanager
def sample_cursor(closed):
    try:
        yield iter([{"isbn": "public-example", "title": "The Odyssey", "author": "Homer"}])
    finally:
        closed.set()


async def demonstrate():
    app = FastAPI()
    closed = asyncio.Event()
    waiting_for_next = asyncio.Event()

    @app.get("/export")
    async def export():
        async def records():
            with sample_cursor(closed) as books:
                for book in books:
                    yield json.dumps(book) + "\n"
                waiting_for_next.set()
                # Simulate an upstream source that has not produced its next record.
                await asyncio.Event().wait()

        return StreamingResponse(records(), media_type="application/x-ndjson")

    config = uvicorn.Config(app, access_log=False, log_level="warning", timeout_graceful_shutdown=2)
    server = uvicorn.Server(config)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.setblocking(False)
        port = listener.getsockname()[1]
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("server stopped before startup")
                    await asyncio.sleep(0.001)
                async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
                    async with client.stream("GET", "/export") as response:
                        print("Status:", response.status_code)
                        response.raise_for_status()
                        print("Content-Type:", response.headers["content-type"])
                        print("First line:", await anext(response.aiter_lines()))
                        await waiting_for_next.wait()
                        print("Resource closed before abort:", closed.is_set())
                    await closed.wait()
                    print("Resource closed after abort:", closed.is_set())
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=5)


def main():
    asyncio.run(demonstrate())


if __name__ == "__main__":
    main()
