import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


def _normalize_database_url(url: str | None) -> str:
    if not url:
        if os.environ.get("VERCEL"):
            return "sqlite:////tmp/schedresq.db"
        return "sqlite:///schedresq.db"
    # Render and Heroku often provide postgres:// which SQLAlchemy 2.x rejects
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


class Config:
    APP_NAME = "SchedResQ"
    APP_FULL_NAME = "Intelligent Timetable Recovery and Optimization System"
    APP_TAGLINE = "Understand. Analyse. Repair. Verify."

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-schedresq-secret-key-change-in-prod")
    FLASK_ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = FLASK_ENV == "development" and os.environ.get("FLASK_DEBUG", "0") == "1"

    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Session & Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = FLASK_ENV == "production"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    WTF_CSRF_ENABLED = True
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB CSV upload limit

    # Coordinator Authentication
    COORDINATOR_USERNAME = os.environ.get("COORDINATOR_USERNAME", "coordinator")
    COORDINATOR_PASSWORD = os.environ.get("COORDINATOR_PASSWORD", "schedresq-admin")

    # Institution & Solver Settings
    INSTITUTION_TIMEZONE = os.environ.get("INSTITUTION_TIMEZONE", "Asia/Kolkata")
    SOLVER_MAX_NODES = int(os.environ.get("SOLVER_MAX_NODES", "5000"))
    SOLVER_TIME_LIMIT_SECONDS = float(os.environ.get("SOLVER_TIME_LIMIT_SECONDS", "5.0"))

    # Optional Gemini AI Settings
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    GEMINI_API_KEY = ""
