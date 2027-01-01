import argparse
import asyncio
from collections import deque
import os
import socket
import subprocess
import threading
import time
from wsgiref.simple_server import WSGIRequestHandler, make_server

from gateway_apps import asgi_app, wsgi_app


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


async def check_asgi_contract():
    incoming = deque(
        [
            {"type": "http.request", "body": b"Du", "more_body": True},
            {"type": "http.request", "body": b"ne"},
        ]
    )
    outgoing = []

    async def receive():
        return incoming.popleft()

    async def send(event):
        outgoing.append(event)

    await asgi_app(
        {"type": "http", "method": "POST", "path": "/echo", "query_string": b"q=python"},
        receive,
        send,
    )
    assert not incoming
    assert outgoing == [
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"text/plain"), (b"content-length", b"4")],
        },
        {"type": "http.response.body", "body": b"Dune", "more_body": False},
    ]
    print("ASGI contract: two chunks became one response")


def curl_request(port):
    print("curl: POST /echo?q=python with four body bytes")
    result = subprocess.run(
        [
            "curl", "--disable", "--noproxy", "*", "--max-time", "5", "--http1.1",
            "--silent", "--show-error", "--verbose", "--data-binary", "Dune",
            f"http://127.0.0.1:{port}/echo?q=python",
        ],
        text=True,
        capture_output=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"},
    )
    for line in result.stderr.splitlines():
        normalized = line.lower()
        if normalized.startswith(
            ("> post ", "< http/", "> content-type:", "< content-type:",
             "> content-length:", "< content-length:")
        ):
            print(line)
    print("curl body:", repr(result.stdout))
    assert result.stdout == "Dune"


def probe_wsgi():
    with make_server("127.0.0.1", 0, wsgi_app, handler_class=QuietHandler) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            curl_request(server.server_port)
        finally:
            server.shutdown()
            worker.join()


def probe_uvicorn():
    import uvicorn

    config = uvicorn.Config(
        asgi_app, lifespan="off", http="h11", log_level="warning", server_header=False,
    )
    server = uvicorn.Server(config)
    # Choose a free port through bind(), then hand the same socket to the server.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        worker.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and worker.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            if not server.started:
                raise RuntimeError("Uvicorn did not start")
            curl_request(port)
        finally:
            server.should_exit = True
            worker.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("contract", "wsgi", "asgi"))
    mode = parser.parse_args().mode
    if mode == "contract":
        asyncio.run(check_asgi_contract())
    elif mode == "wsgi":
        probe_wsgi()
    else:
        probe_uvicorn()


if __name__ == "__main__":
    main()
