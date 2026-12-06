"""Django settings for the local DocuTrust public demo."""

import os
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from core.config import load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env()

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or "docutrust-local-demo-insecure-key-change-before-deployment"
DEBUG = os.environ.get("DJANGO_DEBUG", "1").lower() in {"1", "true", "yes"}
if not DEBUG and SECRET_KEY.startswith("docutrust-local-demo"):
    raise RuntimeError("Set DJANGO_SECRET_KEY before running with DJANGO_DEBUG=0.")


def env_list(name):
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "testserver"] + env_list("DJANGO_ALLOWED_HOSTS")
# Vercel names this deployment's hosts in the environment, so they need no manual entry
VERCEL_HOSTS = [
    host for host in (os.environ.get("VERCEL_URL"), os.environ.get("VERCEL_BRANCH_URL"), os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")) if host
]
ALLOWED_HOSTS += VERCEL_HOSTS

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "site_pages",
    "workspace.apps.WorkspaceConfig",
]

# Custom user model chosen before the first migration so role/department
# fields from the earlier schema are carried forward without later rework.
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "workspace.origin.OriginGuardMiddleware",
    "workspace.dbwake.DatabaseWakeMiddleware",
    "workspace.cors.WorkspaceCorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "docutrust_site.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "docutrust_site.wsgi.application"
ASGI_APPLICATION = "docutrust_site.asgi.application"



def database_from_url(url):
    """Turn a postgres:// URL (Neon, RDS, any host) into a Django DATABASES entry."""
    parts = urlsplit(url)
    if parts.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("DATABASE_URL must start with postgres:// or postgresql://")
    options = dict(parse_qsl(parts.query))
    options.setdefault("sslmode", "require")
    options.setdefault("connect_timeout", "15")  # Neon wakes a sleeping database on the first connection
    host = parts.hostname or ""
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parts.path.lstrip("/")),
        "USER": unquote(parts.username or ""),
        "PASSWORD": unquote(parts.password or ""),
        "HOST": host,
        "PORT": str(parts.port or ""),
        "OPTIONS": options,
        # Reuse connections for a minute, and drop dead ones (a suspended Neon compute closes idle sockets)
        "CONN_MAX_AGE": int(os.environ.get("DOCUTRUST_DB_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
        # Neon's pooled endpoint (PgBouncer, transaction mode) cannot keep server-side cursors
        "DISABLE_SERVER_SIDE_CURSORS": True,
    }


DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
# DOCUTRUST_ALLOW_SQLITE_ON_VERCEL exists only for local rehearsals (`vercel dev` without a database yet).
if not DATABASE_URL and os.environ.get("VERCEL") and not os.environ.get("DOCUTRUST_ALLOW_SQLITE_ON_VERCEL"):
    # Vercel's filesystem is read-only apart from /tmp, so without a connection string the first write would fail
    # with a confusing error. Fail at cold start instead, and say what to set.
    raise RuntimeError(
        "DATABASE_URL is not set. On Vercel the API needs a Postgres connection string (the pooled Neon one) "
        "in the project's environment variables. See docs/DEPLOY.md."
    )
if DATABASE_URL:
    DATABASES = {"default": database_from_url(DATABASE_URL)}
else:
    # Local default: a SQLite file, separate from the legacy Streamlit database.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("DOCUTRUST_DJANGO_DB") or str(BASE_DIR / "data" / "docutrust_django.sqlite3"),
            # IMMEDIATE takes the write lock when a transaction starts, so the audit
            # hash chain cannot hand two writers the same sequence number.
            "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
SITE_URL = os.environ.get("DOCUTRUST_SITE_URL", "http://127.0.0.1:3100")
# Email: set DOCUTRUST_EMAIL_HOST (SES, Brevo, Gmail, any SMTP) to send for real; otherwise messages print to the log.
EMAIL_HOST = os.environ.get("DOCUTRUST_EMAIL_HOST", "")
EMAIL_BACKEND = os.environ.get(
    "DOCUTRUST_EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST else "django.core.mail.backends.console.EmailBackend",
)
EMAIL_PORT = int(os.environ.get("DOCUTRUST_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DOCUTRUST_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DOCUTRUST_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("DOCUTRUST_EMAIL_TLS", "1").lower() in {"1", "true", "yes"}
DEFAULT_FROM_EMAIL = os.environ.get("DOCUTRUST_EMAIL_FROM", "DocuTrust AI <no-reply@localhost>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
WHITENOISE_USE_FINDERS = True  # serve admin files straight from the packages, so no collectstatic step is needed
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").is_dir() else []
STATIC_ROOT = BASE_DIR / "static_collected"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("DOCUTRUST_MEDIA_ROOT") or BASE_DIR / "media").resolve()

# Uploaded documents. Where they live is chosen by DOCUTRUST_STORAGE:
#   filesystem  a folder (default for local use)
#   s3          an S3 bucket or any S3-compatible store (R2, MinIO). On AWS the server's IAM role grants access.
#   database    the database itself (default on Vercel, which has no writable disk)
# Files are only ever served through the API, never by URL.
S3_BUCKET = os.environ.get("DOCUTRUST_S3_BUCKET", "").strip()
STORAGE_KIND = os.environ.get("DOCUTRUST_STORAGE", "").strip().lower() or (
    "s3" if S3_BUCKET else "database" if os.environ.get("VERCEL") else "filesystem"
)
if STORAGE_KIND == "s3":
    _documents = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "region_name": os.environ.get("DOCUTRUST_S3_REGION") or os.environ.get("AWS_REGION") or None,
            "endpoint_url": os.environ.get("DOCUTRUST_S3_ENDPOINT") or None,  # for S3-compatible stores such as R2 or MinIO
            "file_overwrite": False,
            "default_acl": None,
            "querystring_auth": True,
            "signature_version": "s3v4",
            "location": os.environ.get("DOCUTRUST_S3_PREFIX", "documents"),
        },
    }
elif STORAGE_KIND == "database":
    _documents = {"BACKEND": "workspace.dbstorage.DatabaseStorage"}
else:
    _documents = {"BACKEND": "django.core.files.storage.FileSystemStorage"}
STORAGES = {
    "default": _documents,
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Exact origins only. The no-auth demo API does not allow cookies/credentials.
WORKSPACE_CORS_ALLOWED_ORIGINS = tuple(
    origin.strip().rstrip("/")
    for origin in os.environ.get(
        "DOCUTRUST_CORS_ALLOWED_ORIGINS",
        "http://127.0.0.1:3100,http://localhost:3100,http://127.0.0.1:3000,http://localhost:3000",
    ).split(",")
    if origin.strip() and origin.strip() != "*"
)

# The Django admin is the only user of Django sessions. Keep them stateless.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

# Sign-in throttling and abuse counters must be shared by every server instance (Vercel runs many), so they live in
# a database table. Created by migration 0023; locmem would let each instance count on its own.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "docutrust_cache",
        "TIMEOUT": 3600,
        "OPTIONS": {"MAX_ENTRIES": 50_000, "CULL_FREQUENCY": 4},
    }
}

# Behind a proxy (CloudFront, Vercel) -------------------------------------------------------------------------
# The workspace sign-in cookies are first-party: the website proxies /api/workspace/ to this server, so the
# browser only ever talks to one site. "Lax" is therefore right; use "None" only if the API has its own domain.
AUTH_COOKIE_SAMESITE = os.environ.get("DOCUTRUST_COOKIE_SAMESITE", "Lax")
# How many trusted proxies sit in front (each one adds an entry to X-Forwarded-For). 0 means trust none.
# Vercel -> CloudFront -> server is 2. This is what per-IP sign-in throttling counts.
TRUSTED_PROXY_HOPS = int(os.environ.get("DOCUTRUST_TRUSTED_PROXY_HOPS", "0"))
# When set, requests must carry X-Origin-Verify with this value (the website's proxy adds it), so the API cannot be
# reached around the website. Requests that carry it may also name the visitor's address in X-Client-IP.
ORIGIN_SECRET = os.environ.get("DOCUTRUST_ORIGIN_SECRET", "")
CSRF_TRUSTED_ORIGINS = env_list("DOCUTRUST_CSRF_TRUSTED_ORIGINS") + [f"https://{host}" for host in VERCEL_HOSTS]
if os.environ.get("VERCEL") or os.environ.get("DOCUTRUST_BEHIND_PROXY", "").lower() in {"1", "true", "yes"}:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if os.environ.get("VERCEL"):
    SECURE_HSTS_SECONDS = 63072000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
if not DEBUG:
    # Browsers drop "Secure" cookies on plain http, so a self-hosted copy on localhost sets DOCUTRUST_COOKIE_SECURE=0
    _secure_cookies = os.environ.get("DOCUTRUST_COOKIE_SECURE", "1").lower() not in {"0", "false", "no"}
    SESSION_COOKIE_SECURE = _secure_cookies
    CSRF_COOKIE_SECURE = _secure_cookies
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("DOCUTRUST_LOG_LEVEL", "INFO")},
}
