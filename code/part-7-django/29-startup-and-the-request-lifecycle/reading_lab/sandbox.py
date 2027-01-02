import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import django
from django.db import connections
from django.db.migrations.executor import MigrationExecutor


@contextmanager
def database_lab():
    with TemporaryDirectory() as folder:
        os.environ["DJANGO_SETTINGS_MODULE"] = "reading_lab.settings"
        os.environ["DJANGO_READING_LAB_DB"] = str(Path(folder) / "reading.sqlite3")
        django.setup()
        try:
            yield connections["default"]
        finally:
            connections.close_all()


def migrate(connection, name):
    executor = MigrationExecutor(connection)
    targets = [("catalog", name)]
    return executor.migrate(targets).apps
