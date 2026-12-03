from pathlib import Path
import os
from urllib.parse import unquote, urlparse
import uuid

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = bool(os.environ.get("VERCEL"))
SERVER_BOOT_ID = uuid.uuid4().hex
AUTO_LOGOUT_ON_RESTART = os.environ.get(
    "AUTO_LOGOUT_ON_RESTART",
    "False" if IS_VERCEL else "True",
).lower() in ("1", "true", "yes")

_DEV_FALLBACK_SECRET = "django-insecure-local-development-key-change-in-production"
_DISALLOWED_PROD_SECRETS = {
    "",
    _DEV_FALLBACK_SECRET,
    "replace-with-a-strong-random-secret-key",
}


def _load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from a local .env file if present."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def validate_production_settings(debug: bool, secret_key: str) -> str:
    """Reject missing or development fallback secrets when DEBUG is False."""
    if debug:
        return secret_key or _DEV_FALLBACK_SECRET
    cleaned = (secret_key or "").strip()
    if (
        cleaned in _DISALLOWED_PROD_SECRETS
        or cleaned.startswith("django-insecure-")
        or len(cleaned) < 32
    ):
        raise ImproperlyConfigured(
            "A strong SECRET_KEY (at least 32 characters, non-placeholder) is required when DEBUG=False."
        )
    return cleaned


_load_dotenv(BASE_DIR / ".env")

DEBUG = os.environ.get("DEBUG", "False").lower() in ("1", "true", "yes")
SECRET_KEY = validate_production_settings(
    DEBUG,
    os.environ.get("SECRET_KEY", _DEV_FALLBACK_SECRET if DEBUG else ""),
)

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "ALLOWED_HOSTS",
        "localhost,127.0.0.1,.onrender.com,.hf.space,.vercel.app",
    ).split(",")
    if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "https://*.onrender.com,https://*.hf.space,https://*.vercel.app",
    ).split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "farmerapp",
    "govtapp",
    "adminportal",
]

PERPLEXITY_API_KEY = os.environ.get("PERPLEXITY_API_KEY", "")
MODEL_PATH = os.environ.get("MODEL_PATH", str(BASE_DIR / "model_inception.h5"))
MOCK_ML_INFERENCE = os.environ.get("MOCK_ML_INFERENCE", "False").lower() in ("1", "true", "yes")
PRELOAD_ML_MODEL = os.environ.get("PRELOAD_ML_MODEL", "False").lower() in ("1", "true", "yes")
PREDICTION_CACHE_MAX_SIZE = int(os.environ.get("PREDICTION_CACHE_MAX_SIZE", "256"))

# Reverse-proxy & rate-limit settings (only honor X-Forwarded-For behind trusted proxies)
USE_X_FORWARDED_FOR = os.environ.get("USE_X_FORWARDED_FOR", "False").lower() in ("1", "true", "yes")
TRUSTED_PROXY_IPS = [
    ip.strip()
    for ip in os.environ.get("TRUSTED_PROXY_IPS", "").split(",")
    if ip.strip()
]

REDIS_URL = (os.environ.get("REDIS_URL") or os.environ.get("KV_URL") or "").strip()
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "cropsathi-local-cache",
        }
    }

LANGUAGES = [
    ("en", "English"),
    ("bn", "বাংলা"),
    ("hi", "हिन्दी"),
    ("mr", "मराठी"),
    ("kn", "ಕನ್ನಡ"),
]

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "noreply@cropsathi.local")

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'farmersproject.middleware.AutoLogoutOnServerRestartMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "farmersproject.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "assets/templates")],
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

WSGI_APPLICATION = "farmersproject.wsgi.application"

_db_url = (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or "").strip()
if _db_url.startswith(("postgres://", "postgresql://")):
    _parsed_db = urlparse(_db_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _parsed_db.path.lstrip("/") or "cropsathi",
            "USER": unquote(_parsed_db.username or "cropsathi"),
            "PASSWORD": unquote(_parsed_db.password or ""),
            "HOST": _parsed_db.hostname or "localhost",
            "PORT": str(_parsed_db.port or 5432),
        }
    }
elif os.environ.get("DB_ENGINE") == "postgresql" or os.environ.get("PGDATABASE"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", os.environ.get("PGDATABASE", "cropsathi")),
            "USER": os.environ.get("DB_USER", os.environ.get("PGUSER", "cropsathi")),
            "PASSWORD": os.environ.get("DB_PASSWORD", os.environ.get("PGPASSWORD", "")),
            "HOST": os.environ.get("DB_HOST", os.environ.get("PGHOST", "localhost")),
            "PORT": os.environ.get("DB_PORT", os.environ.get("PGPORT", "5432")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_DIRS = [os.path.join(BASE_DIR, "assets/static")]
WHITENOISE_USE_FINDERS = IS_VERCEL
WHITENOISE_MANIFEST_STRICT = False

MEDIA_URL = "/media/"
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", os.path.join(BASE_DIR, "media"))

STORAGES = {
    "default": {
        "BACKEND": "farmersproject.blob_storage.VercelPrivateBlobStorage"
        if os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip()
        else "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"
        if not DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"

SESSION_COOKIE_HTTPONLY = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "True").lower() in ("1", "true", "yes")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE_BYTES + (256 * 1024)
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE_BYTES

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
