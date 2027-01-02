import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("READING_SITE_SECRET", "reading-list-local-course-fixture-only")
DEBUG = os.environ.get("READING_SITE_DEBUG", "0") == "1"
ALLOWED_HOSTS = os.environ.get("READING_SITE_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "reading_site.urls"
WSGI_APPLICATION = "reading_site.wsgi.application"
ASGI_APPLICATION = "reading_site.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "library.apps.LibraryConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("READING_SITE_DB", str(BASE_DIR / "db.sqlite3")),
        "CONN_MAX_AGE": 0,
    },
}
STATIC_URL = "/static/"
LOGIN_REDIRECT_URL = "/books/"
LOGOUT_REDIRECT_URL = "/accounts/login/"
