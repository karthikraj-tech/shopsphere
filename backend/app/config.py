"""Application configuration classes and shared ShopSphere constants."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
# Load backend/.env without overriding variables already set in the terminal.
load_dotenv(dotenv_path=BACKEND_DIR / ".env", override=False)


def normalize_database_url(url: str) -> str:
    """Convert postgresql:// or postgres:// URLs to use psycopg 3."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


class BaseConfig:
    """Shared settings across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-insecure-jwt-change-me")

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # JWT cookie & CSRF settings (enforced in Phase 2+)
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_COOKIE_HTTPONLY = True
    JWT_COOKIE_SECURE = os.environ.get("JWT_COOKIE_SECURE", "false").lower() == "true"
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_CSRF_METHODS = ["POST", "PUT", "PATCH", "DELETE"]
    JWT_ACCESS_CSRF_HEADER_NAME = "X-CSRF-TOKEN"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)

    # Rate limiter defaults
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
    AUTH_REGISTER_RATE_LIMIT = "5 per minute"
    AUTH_LOGIN_RATE_LIMIT = "10 per minute"

    # ShopSphere business rules (single source of truth; money in integer paise)
    SHIPPING_FEE_PAISE = 4900
    FREE_SHIPPING_THRESHOLD_PAISE = 49900
    MAX_CART_ITEM_QTY = 10
    LOW_STOCK_THRESHOLD = 5
    PAYMENT_RESERVATION_MINUTES = 15
    DEFAULT_PAGE_SIZE = 12
    MAX_PAGE_SIZE = 50


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True
    JWT_COOKIE_SECURE = False
    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get(
            "DATABASE_URL",
            f"sqlite:///{BACKEND_DIR / 'instance' / 'shopsphere_dev.db'}",
        )
    )


class TestingConfig(BaseConfig):
    """Fast automated test configuration."""

    TESTING = True
    DEBUG = False
    JWT_COOKIE_SECURE = False
    RATELIMIT_ENABLED = True
    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    )


class ProductionConfig(BaseConfig):
    """Production configuration for Render deployment."""

    DEBUG = False
    JWT_COOKIE_SECURE = True

    @classmethod
    def validate(cls) -> None:
        """Fail fast if required production environment variables are missing."""
        missing = [
            key
            for key in ("SECRET_KEY", "JWT_SECRET_KEY", "DATABASE_URL")
            if not os.environ.get(key)
        ]
        if missing:
            raise RuntimeError(
                f"Missing required production environment variables: {', '.join(missing)}"
            )

    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get("DATABASE_URL", "")
    )


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
