import asyncio
import socket
from contextlib import suppress
from typing import Literal

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse


class Downstream:
    def __init__(self):
        self.hold_started = asyncio.Event()
        self.release_hold = asyncio.Event()
        self.first_wave_closed = asyncio.Event()
        self.stalls_closed = asyncio.Event()
        self.closed_stalls = 0
        self.active = 0
        self.peak = 0

    async def handle(self, reader, writer):
        self.active += 1
        self.peak = max(self.peak, self.active)
        observed_stall_eof = False
        try:
            command = await reader.readline()
            if command == b"stall\n":
                await reader.read()
                observed_stall_eof = True
                return
            if command == b"hold\n":
                self.hold_started.set()
                await self.release_hold.wait()
            writer.write(b"ready\n")
            await writer.drain()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            finally:
                self.active -= 1
                if observed_stall_eof:
                    self.closed_stalls += 1
                    if self.closed_stalls == 2:
                        self.first_wave_closed.set()
                    if self.closed_stalls == 3:
                        self.stalls_closed.set()


class ObservableServer(uvicorn.Server):
    def __init__(self, config):
        super().__init__(config)
        self.draining = asyncio.Event()

    async def shutdown(self, sockets=None):
        self.draining.set()
        await super().shutdown(sockets=sockets)


def build_app(downstream_port):
    app = FastAPI()
    slots = asyncio.Semaphore(2)

    @app.get("/work/{mode}")
    async def do_work(mode: Literal["hold", "ready", "stall"]):
        # The budget includes time waiting for a concurrency slot.
        budget = 4 if mode == "hold" else 0.2
        try:
            async with asyncio.timeout(budget), slots:
                reader, writer = await asyncio.open_connection("127.0.0.1", downstream_port)
                try:
                    writer.write(mode.encode("ascii") + b"\n")
                    await writer.drain()
                    await reader.readuntil(b"\n")
                finally:
                    writer.close()
                    await writer.wait_closed()
        except TimeoutError:
            return JSONResponse({"error": "downstream deadline exceeded"}, status_code=504)
        return {"status": "ready"}

    return app


async def show_requests(base_url, downstream, server):
    async with httpx.AsyncClient(base_url=base_url, timeout=5, trust_env=False) as client:
        # Launch a third request after the first two finish, so both waves actually
        # reach the downstream. The endpoint still owns its own concurrency limit.
        batch = await asyncio.gather(client.get("/work/stall"), client.get("/work/stall"))
        await downstream.first_wave_closed.wait()
        batch.append(await client.get("/work/stall"))
        assert [response.status_code for response in batch] == [504, 504, 504]
        await downstream.stalls_closed.wait()
        assert downstream.peak == 2
        print("Stalled request statuses:", [response.status_code for response in batch])
        print("Peak downstream connections:", downstream.peak)
        print("Downstream saw EOF after timeout:", downstream.closed_stalls)
        recovered = await client.get("/work/ready")
        assert recovered.status_code == 200
        print("Healthy request after timeout:", recovered.status_code)

        pending = asyncio.create_task(client.get("/work/hold"))
        try:
            await downstream.hold_started.wait()
            server.should_exit = True
            await server.draining.wait()
            assert not pending.done()
            print("Request still active when shutdown began:", not pending.done())
            downstream.release_hold.set()
            finished = await pending
            assert finished.status_code == 200
            print("In-flight request drained:", finished.status_code)
        finally:
            downstream.release_hold.set()
            if not pending.done():
                pending.cancel()
                with suppress(asyncio.CancelledError):
                    await pending


async def demonstrate():
    downstream = Downstream()
    fixture = await asyncio.start_server(downstream.handle, "127.0.0.1", 0)
    async with fixture:
        downstream_port = fixture.sockets[0].getsockname()[1]
        config = uvicorn.Config(
            build_app(downstream_port), access_log=False, log_level="warning",
            timeout_graceful_shutdown=2,
        )
        server = ObservableServer(config)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.setblocking(False)
            port = listener.getsockname()[1]
            serving = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(10):
                    while not server.started:
                        if serving.done():
                            await serving
                            raise RuntimeError("server stopped during startup")
                        await asyncio.sleep(0.005)
                    await show_requests(f"http://127.0.0.1:{port}", downstream, server)
            finally:
                server.should_exit = True
                downstream.release_hold.set()
                await asyncio.wait_for(serving, timeout=5)
        print("Server stopped:", serving.done())


def main():
    asyncio.run(demonstrate())


if __name__ == "__main__":
    main()
