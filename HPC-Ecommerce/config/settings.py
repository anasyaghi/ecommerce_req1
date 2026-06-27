"""
Django settings for the High-Performance E-Commerce Backend Engine.

This file wires together the infrastructure used by the non-functional
requirements of the project:

  * PostgreSQL  -> ACID transactions + row-level locking (#1, #7, #8)
  * Redis       -> distributed cache (#6) + Celery broker (#3, #4)
  * Celery      -> asynchronous queues (#3) + scheduled batch job (#4)
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from the .env file (no-op if the file is absent, e.g. inside
# a container where the variables are injected by docker-compose).
load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------------------------------- #
# Core Django                                                                  #
# --------------------------------------------------------------------------- #
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-secret-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "django_celery_beat",
    # Local apps
    "apps.core",
    "apps.accounts",
    "apps.catalog",
    "apps.orders",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves collected static files (admin + DRF browsable API) via gunicorn.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Requirement #5 (Load Distribution): stamps every response with the name
    # of the application server that handled it + the request duration.
    "apps.core.middleware.ServerIdentityMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# --------------------------------------------------------------------------- #
# Database -> PostgreSQL (ACID + row-level locking)                            #
# --------------------------------------------------------------------------- #
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "ecommerce"),
        "USER": os.environ.get("POSTGRES_USER", "ecommerce"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "ecommerce"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}


# --------------------------------------------------------------------------- #
# Cache -> Redis (Requirement #6: Distributed Caching)                         #
# --------------------------------------------------------------------------- #
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": f"{REDIS_URL}/1",
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
    }
}


# --------------------------------------------------------------------------- #
# Celery -> asynchronous queues (#3) + scheduled batch processing (#4)         #
# --------------------------------------------------------------------------- #
CELERY_BROKER_URL = f"{REDIS_URL}/0"
CELERY_RESULT_BACKEND = f"{REDIS_URL}/0"
CELERY_TASK_TRACK_STARTED = True
CELERY_TIMEZONE = "UTC"
# Beat schedule is stored in the database so it can be edited from the admin.
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"


# --------------------------------------------------------------------------- #
# Project-specific knobs (read from .env)                                      #
# --------------------------------------------------------------------------- #
# Requirement #2 (Resource Management): max parallel checkouts per web worker.
MAX_CONCURRENT_CHECKOUTS = int(os.environ.get("MAX_CONCURRENT_CHECKOUTS", "10"))

# Requirement #7 (Concurrency Control): "pessimistic" or "optimistic".
LOCK_STRATEGY = os.environ.get("LOCK_STRATEGY", "pessimistic")

# Requirement #4 (Batch Processing): rows handled per chunk in the daily job.
BATCH_CHUNK_SIZE = int(os.environ.get("BATCH_CHUNK_SIZE", "100"))


# --------------------------------------------------------------------------- #
# Django REST Framework                                                        #
# --------------------------------------------------------------------------- #
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
    ],
}


# --------------------------------------------------------------------------- #
# Logging -> used by the AOP performance-monitoring aspect                     #
# --------------------------------------------------------------------------- #
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "loggers": {
        # Logger written to by apps/core/aop.py (the performance aspect).
        "performance": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}


AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
