"""Flask extension instances, JWT error callbacks, and SQLite FK enforcement."""

from __future__ import annotations

from flask import jsonify
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
limiter = Limiter(key_func=get_remote_address)


@jwt.unauthorized_loader
def _handle_missing_jwt(reason: str):
    return jsonify({"error": reason or "Authentication required"}), 401


@jwt.invalid_token_loader
def _handle_invalid_jwt(reason: str):
    return jsonify({"error": reason or "Invalid authentication token"}), 401


@jwt.expired_token_loader
def _handle_expired_jwt(_jwt_header, _jwt_payload):
    return jsonify({"error": "Session expired. Please log in again."}), 401


@jwt.revoked_token_loader
def _handle_revoked_jwt(_jwt_header, _jwt_payload):
    return jsonify({"error": "Authentication token has been revoked"}), 401


@jwt.needs_fresh_token_loader
def _handle_non_fresh_jwt(_jwt_header, _jwt_payload):
    return jsonify({"error": "Fresh authentication token required"}), 401


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Enforce ON DELETE RESTRICT/CASCADE when running tests on SQLite."""
    module_name = type(dbapi_connection).__module__
    if module_name.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
