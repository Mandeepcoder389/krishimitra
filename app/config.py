import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _build_mysql_uri() -> str:
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    name = os.getenv("DB_NAME", "krishimitra_ai")
    user = quote_plus(os.getenv("DB_USER", "root"))
    password_raw = os.getenv("DB_PASSWORD", "")
    password = quote_plus(password_raw) if password_raw else ""
    auth = f"{user}:{password}" if password else user
    return f"mysql+pymysql://{auth}@{host}:{port}/{name}?charset=utf8mb4"


class Config:
    APP_NAME = os.getenv("APP_NAME", "KrishiMitra")
    APP_ENV = os.getenv("APP_ENV", "development").lower()
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-only-change-me-in-env-krishimitra-ai"

    # Database (Laragon MySQL only in normal runtime)
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("DB_NAME", "krishimitra_ai")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    SQLALCHEMY_DATABASE_URI = os.getenv("SQLALCHEMY_DATABASE_URI") or _build_mysql_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "connect_args": {"charset": "utf8mb4"},
    }

    # Session & Cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # WTF / CSRF
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Mail
    MAIL_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com").strip()
    MAIL_PORT = int(os.getenv("SMTP_PORT", "587") or 587)
    MAIL_USE_TLS = os.getenv("SMTP_USE_TLS", "1").strip() in ("1", "true", "True", "yes")
    MAIL_USERNAME = os.getenv("SMTP_EMAIL", "").strip()
    MAIL_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
    MAIL_DEFAULT_SENDER = (
        os.getenv("MAIL_DEFAULT_SENDER", "").strip()
        or MAIL_USERNAME
        or "noreply@krishimitra.local"
    )

    # Rate Limiting
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = "300 per hour"
    RATELIMIT_HEADERS_ENABLED = True

    # Uploads
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "8"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    PRIVATE_UPLOAD_DIR = BASE_DIR / "instance" / "private_uploads"
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # External APIs
    WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "").strip()
    MARKET_API_KEY = os.getenv("MARKET_API_KEY", "").strip()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = (
        os.getenv("GEMINI_MODEL", "").strip()
        or os.getenv("MGEMINI_MODEL", "").strip()
        or "gemini-3.1-flash-lite"
    )
    GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "models/gemini-embedding-001").strip()

    # Google OAuth 2.0 (Sign in with Google)
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip()

    # ML Paths
    DISEASE_MODEL_PATH = BASE_DIR / os.getenv("DISEASE_MODEL_PATH", "trained_models/plant_disease_model.keras")
    DISEASE_LABELS_PATH = BASE_DIR / os.getenv("DISEASE_LABELS_PATH", "trained_models/plant_disease_labels.json")
    CROP_MODEL_PATH = BASE_DIR / os.getenv("CROP_MODEL_PATH", "trained_models/crop_recommender.joblib")
    CROP_META_PATH = BASE_DIR / os.getenv("CROP_META_PATH", "trained_models/crop_recommender_meta.json")

    # Localization
    SUPPORTED_LANGUAGES = ("en", "bn", "hi")
    DEFAULT_LANGUAGE = "en"
    TRANSLATIONS_DIR = BASE_DIR / "translations"

    # Password Reset
    RESET_TOKEN_EXPIRY_MINUTES = 45

    # Ensure runtime dirs exist
    BASE_DIR = BASE_DIR


class DevelopmentConfig(Config):
    DEBUG = os.getenv("FLASK_DEBUG", "1").strip() in ("1", "true", "True")
    ENV = "development"


class ProductionConfig(Config):
    DEBUG = False
    ENV = "production"
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True

    @classmethod
    def validate(cls) -> None:
        if not os.getenv("SECRET_KEY") or cls.SECRET_KEY.startswith("dev-only-"):
            raise RuntimeError("SECRET_KEY must be set to a strong random value in production.")
        if not cls.DB_PASSWORD:
            raise RuntimeError("DB_PASSWORD must be configured for production MySQL.")


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URI", _build_mysql_uri())
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
