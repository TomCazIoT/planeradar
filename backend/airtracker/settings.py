"""Configuration Django d'AirTracker."""

import os
from pathlib import Path

from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

APP_VERSION = os.environ.get("APP_VERSION", "0.1.0")


def env_bool(name: str, default: bool = False) -> bool:
    """Lit une variable d'environnement booléenne."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    """Lit une variable d'environnement entière."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} doit être un entier.") from exc


def env_list(name: str, default: str = "") -> list[str]:
    """Lit une variable d'environnement contenant une liste séparée par des virgules."""
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


DEBUG = env_bool("DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        # Clé de développement uniquement : ne jamais l'utiliser hors DEBUG.
        SECRET_KEY = "dev-only-insecure-secret-key"
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY doit être renseignée lorsque DEBUG est désactivé."
        )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
if not CSRF_TRUSTED_ORIGINS:
    local_port = os.environ.get("AIRTRACKER_PORT", "8090")
    CSRF_TRUSTED_ORIGINS = [
        f"http://localhost:{local_port}",
        f"http://127.0.0.1:{local_port}",
    ]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE")
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE")
SESSION_COOKIE_SAMESITE = "Lax"
# Durée, en secondes, d'une session ouverte avec « rester connecté ».
SESSION_COOKIE_AGE = env_int("SESSION_COOKIE_AGE", 1209600)
CSRF_COOKIE_SAMESITE = "Lax"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "apps.system",
    "apps.sites",
    "apps.opensky",
    "apps.collector",
    "apps.tracking",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.system.middleware.PasswordChangeRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "airtracker.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "airtracker.wsgi.application"
ASGI_APPLICATION = "airtracker.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("POSTGRES_DB", "airtracker"),
        "USER": os.environ.get("POSTGRES_USER", "airtracker"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", 60),
        "OPTIONS": {"connect_timeout": 5},
    }
}

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "TIMEOUT": 300,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = os.environ.get("TIME_ZONE", "Europe/Paris")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = Path(os.environ.get("STATIC_ROOT", BASE_DIR / "staticfiles"))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_RATES": {"login": "10/hour", "password": "10/hour"},
    # Nginx est le seul proxy : la dernière adresse de X-Forwarded-For est celle
    # qu'il a vue. Sans ce réglage, DRF prend l'en-tête entier, modifiable par le
    # client, et la limite de connexion se contourne.
    "NUM_PROXIES": 1,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        *(["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    ],
    "DEFAULT_PAGINATION_CLASS": "airtracker.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 25,
}

# Géocodage
# Fournisseur explicite : Nominatim. La politique d'utilisation impose un
# User-Agent identifiant l'application, au plus une requête par seconde et la
# mise en cache des résultats. Ces règles sont appliquées dans le service.
GEOCODER_URL = os.environ.get("GEOCODER_URL", "https://nominatim.openstreetmap.org")
GEOCODER_USER_AGENT = os.environ.get(
    "GEOCODER_USER_AGENT", "AirTracker/0.1 (self-hosted application)"
)
GEOCODER_TIMEOUT = env_int("GEOCODER_TIMEOUT", 5)
GEOCODER_CACHE_TIMEOUT = env_int("GEOCODER_CACHE_TIMEOUT", 86400)

# OpenSky Network
OPENSKY_BASE_URL = os.environ.get("OPENSKY_BASE_URL", "https://opensky-network.org/api")
OPENSKY_TOKEN_URL = os.environ.get(
    "OPENSKY_TOKEN_URL",
    "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token",
)
OPENSKY_CLIENT_ID = os.environ.get("OPENSKY_CLIENT_ID", "")
OPENSKY_CLIENT_SECRET = os.environ.get("OPENSKY_CLIENT_SECRET", "")
OPENSKY_TIMEOUT = env_int("OPENSKY_TIMEOUT", 10)
OPENSKY_MAX_RETRIES = env_int("OPENSKY_MAX_RETRIES", 3)

# Base aéronefs OpenSky (modèle, constructeur, immatriculation)
AIRCRAFT_DB_URL = os.environ.get("AIRCRAFT_DB_URL") or (
    "https://s3.opensky-network.org/data-samples/metadata/aircraft-database-complete-2025-08.csv"
)

COLLECTION_INTERVAL = env_int("COLLECTION_INTERVAL", 60)
# Marge interrogée autour du rayon de chaque site (environ 60 s de vol à 250 m/s).
COLLECTION_MARGIN_M = env_int("COLLECTION_MARGIN_M", 15_000)
# Valeurs initiales des réglages modifiables depuis l'interface (AppSettings).
DEFAULT_SITE_RADIUS_M = env_int("DEFAULT_RADIUS_M", 1000)
POSITION_RETENTION_DAYS = env_int("POSITION_RETENTION_DAYS", 90)
MAX_SITES = env_int("MAX_SITES", 2)
UNLINKED_TRACK_RETENTION_MINUTES = env_int("UNLINKED_TRACK_RETENTION_MINUTES", 60)
# Pas du planificateur : la collecte n'est lancée que si l'intervalle réglé est écoulé.
COLLECTOR_TICK_SECONDS = env_int("COLLECTOR_TICK_SECONDS", 10)

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/1")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/2")
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 240
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ROUTES = {"collector.run_collection": {"queue": "collector"}}
CELERY_BEAT_SCHEDULE = {
    "collector-run-collection": {
        "task": "collector.run_collection",
        "schedule": COLLECTOR_TICK_SECONDS,
    },
    "aircraft-import-metadata": {
        "task": "aircraft.import_metadata",
        "schedule": crontab(hour=3, minute=0, day_of_week=1),
    },
    "tracking-purge-track-points": {
        "task": "tracking.purge_track_points",
        "schedule": 15 * 60,
    },
    "tracking-purge-expired-trajectories": {
        "task": "tracking.purge_expired_trajectories",
        "schedule": crontab(hour=3, minute=30),
    },
}

LOG_LEVEL = os.environ.get("DJANGO_LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}
