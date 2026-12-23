"""Application configuration for Krikbuzz Live."""
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


def _parse_origins(raw: str) -> list[str]:
    origins = [o.strip() for o in (raw or "").split(",") if o.strip()]
    return origins or ["http://localhost:5000", "http://127.0.0.1:5000"]


def _normalize_db_url(raw: str) -> str:
    url = (raw or "").strip()
    if url.startswith("mysql://"):
        return "mysql+pymysql://" + url[len("mysql://"):]
    return url


class Config:
    """Base configuration shared across environments."""

    ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = ENV == "development"
    TESTING = False

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-change-in-production")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.getenv("JWT_EXPIRES_HOURS", "24")))
    JWT_TOKEN_LOCATION = ["headers"]

    # Database — MySQL 8+ in production.
    # Automatically normalizes Railway/Render mysql:// URLs to mysql+pymysql://
    SQLALCHEMY_DATABASE_URI = _normalize_db_url(
        os.getenv(
            "DATABASE_URL",
            "mysql+pymysql://root:root@localhost:3306/krikbuzz_live",
        )
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # Request size limit (1 MB)
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024

    # Redis
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    USE_REDIS_QUEUE = os.getenv("USE_REDIS_QUEUE", "false").lower() in ("1", "true", "yes")

    # CORS
    CORS_ORIGINS = _parse_origins(
        os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5000,http://127.0.0.1:5000,http://localhost:5500,http://127.0.0.1:5500,http://localhost:3000",
        )
    )

    # AI (Google Gemini)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    AI_TIMEOUT_SECONDS = float(os.getenv("AI_TIMEOUT_SECONDS", "4.0"))
    MODERATION_FALLBACK_POLICY = os.getenv("MODERATION_FALLBACK_POLICY", "strict").strip().lower()

    # Simulator
    DEMO_MATCH_ID = os.getenv("DEMO_MATCH_ID", "demo")
    SIMULATOR_INTERVAL_SECONDS = float(os.getenv("SIMULATOR_INTERVAL_SECONDS", "2.5"))
    SIMULATOR_LOCK_TTL_SECONDS = int(os.getenv("SIMULATOR_LOCK_TTL_SECONDS", "15"))

    # Chat rate limiting
    CHAT_RATE_LIMIT_MAX = 5
    CHAT_RATE_LIMIT_WINDOW_SECONDS = 10


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    USE_REDIS_QUEUE = False
    GEMINI_API_KEY = ""
    MODERATION_FALLBACK_POLICY = "strict"
    JWT_SECRET_KEY = "test-jwt-secret-key-for-automated-tests-only"
    SECRET_KEY = "test-secret-key-for-automated-tests-only"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
