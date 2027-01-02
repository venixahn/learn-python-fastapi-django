import os
import re
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx

from worker_apps import DJANGO_PROJECT


def wait_for_url(server, log):
    deadline = monotonic() + 12
    while monotonic() < deadline and server.poll() is None:
        match = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", log.read_text())
        if match:
            return match[1]
        sleep(0.03)
    raise RuntimeError(log.read_text())


def check_health(url, path, label):
    deadline = monotonic() + 10

    def request():
        try:
            with httpx.Client(trust_env=False, timeout=1) as client:
                response = client.get(url + path, headers={"Connection": "close"})
        except httpx.RequestError:
            return None
        response.raise_for_status()
        assert response.json() == {"status": "ok"}
        return int(response.headers["x-lab-pid"])

    pids = set()
    with ThreadPoolExecutor(max_workers=8) as workers:
        while len(pids) < 2 and monotonic() < deadline:
            pids.update(pid for pid in workers.map(lambda _: request(), range(8)) if pid)
            sleep(0.03)
    if len(pids) != 2:
        raise RuntimeError(f"Expected two serving workers, found {len(pids)}")
    print(f"{label}: health 200 from {len(pids)} distinct worker processes")


def check_server(folder, config, label, factory, path, lifespan):
    log = folder / f"{label}.log"
    with log.open("w") as writer:
        server = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", f"worker_apps:{factory}", "--factory",
                "--app-dir", str(Path(__file__).resolve().parent), "--host", "127.0.0.1",
                "--port", "0", "--workers", "2", "--lifespan", lifespan,
                "--limit-concurrency", "32", "--no-access-log",
            ],
            stdout=writer, stderr=subprocess.STDOUT, env=config,
        )
        try:
            check_health(wait_for_url(server, log), path, label)
        finally:
            if server.poll() is None:
                server.send_signal(signal.SIGINT)
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
                raise
    messages = log.read_text()
    assert messages.count("Started server process") == messages.count("Finished server process") == 2
    print(f"{label}: 2 worker starts, 2 orderly stops")
    if lifespan == "on":
        assert messages.count("Application startup complete") == 2
        assert messages.count("Application shutdown complete") == 2
        print(f"{label}: application startup and shutdown acknowledged by both workers")


def main():
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        config = {
            **os.environ,
            "READING_API_DB": str(folder / "fastapi.sqlite3"),
            "READING_SITE_DB": str(folder / "django.sqlite3"),
            "READING_SITE_SECRET": token_urlsafe(48),
            "READING_SITE_DEBUG": "0",
            "READING_SITE_HOSTS": "127.0.0.1",
        }
        subprocess.run(
            [sys.executable, str(DJANGO_PROJECT / "manage.py"), "migrate", "--noinput", "--verbosity", "0"],
            env=config, check=True,
        )
        check_server(folder, config, "Django", "django_app", "/health/", "off")
        check_server(folder, config, "FastAPI", "fastapi_app", "/health", "on")


if __name__ == "__main__":
    main()
