"""
Django settings.

Everything secret or environment-specific comes from environment variables, so the
same code runs locally and in production. Copy `.env.example` to `.env` for local use.
Nothing secret belongs in this file.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    """Tiny .env loader (KEY=value lines) so local setup needs no extra package."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv(BASE_DIR / ".env")


def env(name: str, default=None):
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
TESTING = env_bool("DJANGO_TESTING", False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG or TESTING:
        SECRET_KEY = "dev-only-insecure-key-never-use-in-production"
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DEBUG is off.")

# Keys for the encrypted personal fields (see crypto.py). Empty: derived from SECRET_KEY.
DATA_ENCRYPTION_KEYS = env_list("DATA_ENCRYPTION_KEYS")

# Render tells each service its own public hostname, so a deploy there needs no
# manual host settings. Set the variables below for a custom domain or another host.
RENDER_HOST = env("RENDER_EXTERNAL_HOSTNAME", "")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG or TESTING else "")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

# The one header that carries the visitor's address (see network.py). Render sits behind
# Cloudflare, which overwrites this header, so visitors can't forge it.
CLIENT_IP_HEADER = env("CLIENT_IP_HEADER", "CF-Connecting-IP" if RENDER_HOST else "")

# Public URL of the site, used in activation and password-reset emails.
SITE_URL = (env("SITE_URL") or (f"https://{RENDER_HOST}" if RENDER_HOST else "http://localhost:5173")).rstrip("/")
SITE_NAME = env("SITE_NAME", "Ezwa")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "users.apps.UsersConfig",
    "projects.apps.ProjectsConfig",
    "categories.apps.CategoriesConfig",
    "comments.apps.CommentsConfig",
    "tags.apps.TagsConfig",
    "home.apps.HomeConfig",
    "moderation.apps.ModerationConfig",
    "assistant.apps.AssistantConfig",
]

AUTH_USER_MODEL = "users.User"
# The donation index carries extra columns on Postgres; SQLite (local) just ignores them.
SILENCED_SYSTEM_CHECKS = ["models.W040"]

MIDDLEWARE = [
    "crowdfunding_projectt.observability.RequestLogMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "crowdfunding_projectt.security.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "crowdfunding_projectt.urls"

# The React build (frontend/dist) is served by Django in production, so the app
# and the API share one origin: cookies stay first-party and no CORS is needed.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates", FRONTEND_DIST],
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

WSGI_APPLICATION = "crowdfunding_projectt.wsgi.application"

# --- Database: SQLite locally, Postgres when DATABASE_URL is set ---------------
if env("DATABASE_URL"):
    import dj_database_url

    DATABASES = {
        "default": dj_database_url.parse(env("DATABASE_URL"), conn_max_age=600, conn_health_checks=True)
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Passwords ------------------------------------------------------------------
# New passwords use Argon2id. Older PBKDF2 hashes still work and are upgraded the next
# time their owner signs in.
PASSWORD_HASHERS = [
    "users.hashers.LeanArgon2Hasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # links expire after 24 hours

# --- Email ----------------------------------------------------------------------
# Without SMTP settings, emails are printed to the console (fine for local work).
if env("EMAIL_HOST") and env("EMAIL_HOST_USER"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = int(env("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
    EMAIL_TIMEOUT = 20
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
MAIL_IN_BACKGROUND = not TESTING
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", f"{SITE_NAME} <no-reply@localhost>")

# --- Internationalisation -------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True

# --- API ------------------------------------------------------------------------
REST_FRAMEWORK = {
    # Session cookies (HttpOnly) + CSRF instead of tokens in localStorage, so a
    # script injected into the page cannot read the user's credentials.
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_THROTTLE_CLASSES": [
        "crowdfunding_projectt.throttles.AnonThrottle",
        "crowdfunding_projectt.throttles.UserThrottle",
        "crowdfunding_projectt.throttles.ScopedThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "300/hour",
        "user": "2000/hour",
        "login": "10/min",
        "register": "5/hour",
        "password_reset": "5/hour",
        "donate": "30/hour",
        "write": "60/hour",
        "report": "20/day",
        "ai": "30/hour",
    },
    "EXCEPTION_HANDLER": "crowdfunding_projectt.errors.api_exception_handler",
}
if TESTING:
    # Tests exercise many requests quickly; the rate-limit test sets its own tight limit.
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {k: "100000/min" for k in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]}

# --- Sessions, cookies and HTTPS -------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # the SPA reads it and sends it back as X-CSRFToken

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

if not DEBUG and not TESTING:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_REDIRECT_EXEMPT = [r"^(healthz|readyz)$"]

# --- Static files and uploads ----------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [FRONTEND_DIST] if FRONTEND_DIST.exists() else []

# Vite puts a hash of the content in each file name, so those can be cached for good.
# WhiteNoise only recognises Django's own hashes by itself, and gave these 60 seconds.
WHITENOISE_IMMUTABLE_FILE_TEST = r"(^/static/assets/.+-[\w-]{8}\.\w+$)|(\.[0-9a-f]{12}\.\w+$)"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if DEBUG or TESTING
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
# In production, uploads go to S3-compatible storage (e.g. Cloudflare R2), because
# most hosts wipe the local disk on every deploy.
if env("S3_BUCKET"):
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("S3_BUCKET"),
            "endpoint_url": env("S3_ENDPOINT_URL"),
            "access_key": env("S3_ACCESS_KEY_ID"),
            "secret_key": env("S3_SECRET_ACCESS_KEY"),
            "custom_domain": env("S3_PUBLIC_DOMAIN"),
            "region_name": env("S3_REGION", "auto"),
            "default_acl": None,
            "querystring_auth": not env("S3_PUBLIC_DOMAIN"),
            "file_overwrite": False,
        },
    }

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 30 * 1024 * 1024  # 5 images × 5 MB plus form fields
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200

# --- Cache (rate limits, failed sign-ins, the home page) -------------------------
# In memory by default, which is exact only while there is ONE worker process (start.sh
# runs one, with threads). Set REDIS_URL before adding workers, or each one counts alone.
if env("REDIS_URL"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")}}
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            # The default of 300 entries would let an attacker push their own counter out.
            "OPTIONS": {"MAX_ENTRIES": 50_000},
        }
    }
HOME_CACHE_SECONDS = 0 if TESTING else 60

# --- AI campaign assistant (optional) --------------------------------------------
# Uses Cloudflare Workers AI over its REST API. Without these, the assistant falls
# back to built-in, rule-based guidance so the feature still works.
AI_ACCOUNT_ID = env("CLOUDFLARE_ACCOUNT_ID", "")
AI_API_TOKEN = env("CLOUDFLARE_AI_TOKEN", "")
AI_MODEL = env("AI_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast")

# --- Logging --------------------------------------------------------------------
SLOW_REQUEST_MS = 1000
QUIET_PATHS = {"/healthz", "/readyz"}  # the platform asks every few seconds
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "crowdfunding_projectt.observability.JsonFormatter"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", **({} if DEBUG or TESTING else {"formatter": "json"})},
    },
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        **({"ezwa": {"level": "CRITICAL"}, "django.request": {"level": "CRITICAL"}} if TESTING else {}),
    },
}

# --- Search engines ---------------------------------------------------------------
# From Google Search Console > HTML tag: only the value inside content="…".
GOOGLE_SITE_VERIFICATION = env("GOOGLE_SITE_VERIFICATION", "")

# Published at /.well-known/security.txt
SECURITY_CONTACT = env(
    "SECURITY_CONTACT", "https://github.com/ayaemx/crowdfunding_project-Django/security/advisories/new"
)
