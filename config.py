import os
from datetime import timedelta
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-fallback-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(basedir, 'instance', 'rvce_events.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}}

    # Security & Auth
    ALLOWED_EMAIL_DOMAIN = os.environ.get("ALLOWED_EMAIL_DOMAIN", "rvce.edu.in").lower()
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 3600

    # Rate Limiting
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    # Uploads
    UPLOAD_FOLDER = os.path.join(basedir, "app", "static", "uploads")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB limit
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Campus Coordinates (Mysuru Road, Bengaluru - verify on map)
    CAMPUS_NAME = "RV College of Engineering, Mysuru Road, Bengaluru"
    CAMPUS_LAT = float(os.environ.get("CAMPUS_LAT", 12.9237))
    CAMPUS_LNG = float(os.environ.get("CAMPUS_LNG", 77.4987))

    # Domain constants
    DEPARTMENTS = [
        "CSE",
        "ISE",
        "AIML",
        "ECE",
        "EEE",
        "ME",
        "Civil",
        "Aerospace",
        "Biotechnology",
        "Chemical",
    ]
    CATEGORIES = [
        "Technical",
        "Cultural",
        "Sports",
        "Workshop",
        "Seminar",
        "Placement",
    ]


class TestConfig(Config):
    """Testing configuration using in-memory SQLite."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = True
    RATELIMIT_STORAGE_URI = "memory://"
