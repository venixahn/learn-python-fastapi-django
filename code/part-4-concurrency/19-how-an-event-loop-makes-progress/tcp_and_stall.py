import asyncio
from time import perf_counter, sleep


async def read_from_server():
    request_seen = asyncio.Event()
    release_response = asyncio.Event()
    handler_done = asyncio.Event()
    client_read_started = asyncio.Event()

    async def handle(reader, writer):
        try:
            await reader.readline()
            request_seen.set()
            await release_response.wait()
            writer.write(b"book record\n")
            await writer.drain()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            finally:
                handler_done.set()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    async with server:
        port = server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)

        async def read_reply():
            client_read_started.set()
            return await reader.readline()

        try:
            writer.write(b"get book\n")
            await writer.drain()
            pending = asyncio.create_task(read_reply())
            try:
                await request_seen.wait()
                await client_read_started.wait()
                print("Client read still pending:", not pending.done())
                release_response.set()
                print("Client received:", (await pending).decode().strip())
            finally:
                if not pending.done():
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
        finally:
            release_response.set()
            writer.close()
            await writer.wait_closed()
        await handler_done.wait()


async def heartbeat(use_thread):
    loop = asyncio.get_running_loop()
    finished = loop.create_future()
    start = perf_counter()
    loop.call_later(0.01, lambda: finished.set_result(perf_counter() - start))
    if use_thread:
        await asyncio.to_thread(sleep, 0.08)
    else:
        sleep(0.08)
    return await finished


async def demonstrate():
    async with asyncio.timeout(5):
        await read_from_server()
    blocked = await heartbeat(use_thread=False)
    offloaded = await heartbeat(use_thread=True)
    print(f"10 ms timer with direct blocking: {blocked * 1000:.1f} ms")
    print(f"10 ms timer with work offloaded: {offloaded * 1000:.1f} ms")


def main():
    asyncio.run(demonstrate())


if __name__ == "__main__":
    main()
