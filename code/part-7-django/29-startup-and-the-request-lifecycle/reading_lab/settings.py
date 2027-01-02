import os

from reading_lab.trace import events


events.append("settings: module loaded")

SECRET_KEY = "django-insecure-local-reading-lab-fixture"
ALLOWED_HOSTS = ["testserver"]
ROOT_URLCONF = "reading_lab.urls"
INSTALLED_APPS = ["reading_lab.catalog.apps.CatalogConfig"]
MIDDLEWARE = ["reading_lab.middleware.trace_request"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = {
    alias: {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DJANGO_READING_LAB_DB", ":memory:"),
        "OPTIONS": {"timeout": 0.05},
    }
    for alias in ("default", "other")
}
