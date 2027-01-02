import json
import os
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx


HERE = Path(__file__).resolve().parent
CODE = HERE.parents[1]
DJANGO_PROJECT = CODE / "part-7-django" / "33-templates-forms-sessions-and-permissions"
IMPORTER = CODE / "part-3-python-projects" / "16-testing-tooling-and-releases"
SHARED = {"isbn": "shared/odyssey", "title": "The Odyssey", "author": "Homer"}


class FormTokenParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = None

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            fields = dict(attrs)
            if fields.get("name") == "csrfmiddlewaretoken":
                self.token = fields.get("value")


def form_token(response):
    response.raise_for_status()
    parser = FormTokenParser()
    parser.feed(response.text)
    assert parser.token, "Django did not render the CSRF form field"
    return parser.token


def login(browser, actor, token=None):
    path = "/accounts/login/"
    if token is None:
        token = form_token(browser.get(path))
    response = browser.post(path, data={
        "username": actor,
        "password": f"{actor}-reading-fixture",
        "csrfmiddlewaretoken": token,
    })
    assert response.status_code == 302, response.text
    assert response.headers["location"] == "/books/"


def management(environment, *arguments):
    result = subprocess.run(
        [sys.executable, "-B", str(DJANGO_PROJECT / "manage.py"), *arguments],
        check=True, text=True, capture_output=True, timeout=20, env=environment,
    )
    return result.stdout


def prepare_state(folder):
    django_db = folder / "django.sqlite3"
    fastapi_db = folder / "fastapi.sqlite3"
    environment = {
        **os.environ,
        "READING_SITE_DB": str(django_db),
        "READING_SITE_SECRET": secrets.token_urlsafe(48),
        "READING_SITE_HOSTS": "127.0.0.1",
        "READING_SITE_DEBUG": "0",
        "READING_API_DB": str(fastapi_db),
        "DJANGO_SETTINGS_MODULE": "reading_site.settings",
        "PY_COLORS": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    migrations = management(environment, "migrate", "--noinput")
    assert "Applying library.0001_initial... OK" in migrations, migrations
    management(environment, "seed_reading_list")

    sys.path.insert(0, str(IMPORTER / "src"))
    try:
        from reading_list.importer import import_books
    finally:
        sys.path.pop(0)
    source = folder / "seed.jsonl"
    source.write_text(json.dumps(SHARED) + "\n", encoding="utf-8")
    assert import_books(source, fastapi_db) == 1
    return environment


@contextmanager
def server(folder, name, module, app_directory, environment, lifespan):
    log_path = folder / f"{name}.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [
                sys.executable, "-B", "-m", "uvicorn", module, "--app-dir",
                str(app_directory), "--host", "127.0.0.1", "--port", "0",
                "--lifespan", lifespan, "--timeout-graceful-shutdown", "2", "--no-access-log",
            ],
            env=environment, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            deadline = monotonic() + 6
            while monotonic() < deadline and process.poll() is None:
                output = log_path.read_text(encoding="utf-8")
                match = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", output)
                if match:
                    break
                sleep(0.02)
            else:
                raise RuntimeError(f"{name} did not start:\n{log_path.read_text(encoding='utf-8')}")
            yield match.group(1)
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise RuntimeError(f"{name} did not stop within the shutdown budget")


@contextmanager
def both_servers(folder, environment):
    with (
        server(folder, "fastapi", "fastapi_entry:app", HERE, environment, "on") as fastapi_url,
        server(folder, "django", "reading_site.asgi:application", DJANGO_PROJECT, environment, "off")
        as django_url,
    ):
        yield fastapi_url, django_url


def smoke_test(fastapi_url, django_url):
    with (
        httpx.Client(
            base_url=fastapi_url, headers={"Authorization": "Bearer fixture-alice"},
            trust_env=False, timeout=4,
        ) as api,
        httpx.Client(base_url=django_url, trust_env=False, timeout=4) as browser,
    ):
        for label, client in (("FastAPI", api), ("Django", browser)):
            response = client.get("/health/")
            assert response.status_code == 200 and response.json() == {"status": "ok"}
            print(f"{label} GET /health/: {response.status_code} {response.json()}")
        api_response = api.get("/books")
        assert api_response.status_code == 200 and api_response.json() == [SHARED]
        login(browser, "alice")
        django_response = browser.get("/books/")
        assert django_response.status_code == 200 and SHARED["title"] in django_response.text
        print(f"FastAPI authenticated read: {api_response.status_code} {api_response.json()[0]['title']}")
        print(f"Django authenticated read: {django_response.status_code} {SHARED['title']}")


def main():
    with TemporaryDirectory(prefix="reading-list-deployment-") as scratch:
        folder = Path(scratch)
        environment = prepare_state(folder)
        print("Django migration applied: library.0001_initial")
        print("Separate SQLite files seeded with the same shared record.")
        with both_servers(folder, environment) as (fastapi_url, django_url):
            smoke_test(fastapi_url, django_url)
        print("Both HTTP processes stopped.")


if __name__ == "__main__":
    main()
