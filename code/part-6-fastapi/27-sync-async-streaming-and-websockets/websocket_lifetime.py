from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.testclient import TestClient


def main():
    app = FastAPI()
    lifecycle = []

    @app.websocket("/updates")
    async def updates(socket: WebSocket):
        await socket.accept()
        lifecycle.append("accepted")
        try:
            while True:
                title = await socket.receive_text()
                await socket.send_json({"received": title})
        except WebSocketDisconnect as error:
            lifecycle.append(f"disconnected with code {error.code}")
        finally:
            lifecycle.append("released connection state")

    with TestClient(app) as client:
        with client.websocket_connect("/updates") as socket:
            socket.send_text("The Odyssey")
            print("First reply:", socket.receive_json())
            socket.send_text("Emma")
            print("Second reply:", socket.receive_json())
    print("Lifecycle:", " → ".join(lifecycle))


if __name__ == "__main__":
    main()
