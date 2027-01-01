import asyncio
import threading
from time import perf_counter

import httpx
from fastapi import FastAPI


async def experiment(kind):
    app = FastAPI()
    loop = asyncio.get_running_loop()
    loop_thread = threading.get_ident()
    started = asyncio.Event()
    release_async = asyncio.Event()
    release_thread = threading.Event()
    began = 0.0

    def mark_start():
        nonlocal began
        began = perf_counter()
        loop.call_soon_threadsafe(started.set)

    @app.get("/work/sync")
    def sync_work():
        mark_start()
        return {
            "loop_thread": threading.get_ident() == loop_thread,
            "peer_released": release_thread.wait(2),
        }

    @app.get("/work/async")
    async def async_work():
        mark_start()
        async with asyncio.timeout(2):
            await release_async.wait()
        return {"loop_thread": threading.get_ident() == loop_thread, "peer_released": True}

    @app.get("/work/blocking")
    async def blocking_work():
        mark_start()
        # This OS-thread wait cannot be released by /peer on the same loop.
        return {
            "loop_thread": threading.get_ident() == loop_thread,
            "peer_released": release_thread.wait(0.12),
        }

    @app.get("/peer")
    async def peer():
        release_thread.set()
        release_async.set()
        return {"delay_ms": (perf_counter() - began) * 1000}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        async def request_work():
            return (await client.get(f"/work/{kind}")).raise_for_status().json()

        async with asyncio.timeout(3), asyncio.TaskGroup() as tasks:
            work = tasks.create_task(request_work())
            await started.wait()
            probe = (await client.get("/peer")).raise_for_status().json()
        outcome = work.result()
    print(
        f"{kind:<8} loop thread: {outcome['loop_thread']}; "
        f"peer released work: {outcome['peer_released']}; delay: {probe['delay_ms']:.1f} ms"
    )


async def demonstrate():
    for kind in ("sync", "async", "blocking"):
        await experiment(kind)


def main():
    asyncio.run(demonstrate())


if __name__ == "__main__":
    main()
