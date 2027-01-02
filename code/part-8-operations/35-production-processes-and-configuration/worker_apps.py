import os
import sys
from pathlib import Path


CODE = Path(__file__).resolve().parents[2]
DJANGO_PROJECT = CODE / "part-7-django" / "33-templates-forms-sessions-and-permissions"
FASTAPI_LESSON = CODE / "part-6-fastapi" / "26-auth-authorization-and-api-errors"


def identify_worker(app):
    async def wrapped(scope, receive, send):
        async def send_with_pid(message):
            if message["type"] == "http.response.start":
                headers = [*message["headers"], (b"x-lab-pid", str(os.getpid()).encode("ascii"))]
                message = {**message, "headers": headers}
            await send(message)

        await app(scope, receive, send_with_pid)

    return wrapped


def django_app():
    sys.path.insert(0, str(DJANGO_PROJECT))
    from reading_site.asgi import application

    return identify_worker(application)


def fastapi_app():
    sys.path.insert(0, str(FASTAPI_LESSON))
    from reading_api import create_app

    app = create_app(os.environ["READING_API_DB"])

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return identify_worker(app)
