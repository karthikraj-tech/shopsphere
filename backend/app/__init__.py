"""Flask application factory for ShopSphere."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask

from app.cli import register_cli
from app.config import CONFIG_BY_NAME, DevelopmentConfig, normalize_database_url
from app.extensions import db, jwt, limiter, migrate
from app.routes import register_blueprints
from app.utils.errors import register_error_handlers


def create_app(
    config_name: str | None = None,
    config_override: dict[str, Any] | None = None,
) -> Flask:
    """Build and configure a Flask application instance."""
    flask_app = Flask(__name__, instance_relative_config=True)

    env_name = (config_name or os.environ.get("FLASK_ENV") or "development").lower()
    config_cls = CONFIG_BY_NAME.get(env_name, DevelopmentConfig)
    flask_app.config.from_object(config_cls)

    if config_override:
        flask_app.config.update(config_override)

    # Ensure database URL from environment or override is always normalized to psycopg 3.
    if env_name == "testing":
        db_url = (
            (config_override or {}).get("SQLALCHEMY_DATABASE_URI")
            or os.environ.get("TEST_DATABASE_URL")
            or flask_app.config.get("SQLALCHEMY_DATABASE_URI")
        )
    else:
        db_url = (
            (config_override or {}).get("SQLALCHEMY_DATABASE_URI")
            or os.environ.get("DATABASE_URL")
            or flask_app.config.get("SQLALCHEMY_DATABASE_URI")
        )

    if db_url:
        normalized = normalize_database_url(db_url)
        flask_app.config["SQLALCHEMY_DATABASE_URI"] = normalized
        if normalized.startswith("sqlite:///") and ":memory:" not in normalized:
            sqlite_path = Path(normalized.removeprefix("sqlite:///"))
            sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    if hasattr(config_cls, "validate") and not config_override:
        config_cls.validate()

    # Ensure SQLAlchemy models are imported before Migrate initializes.
    from app import models as _models  # noqa: F401

    db.init_app(flask_app)
    migrate.init_app(flask_app, db)
    jwt.init_app(flask_app)
    limiter.init_app(flask_app)

    register_blueprints(flask_app)
    register_error_handlers(flask_app)
    register_cli(flask_app)

    return flask_app
