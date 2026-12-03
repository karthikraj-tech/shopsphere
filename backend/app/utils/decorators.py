"""Authentication and role-authorization decorators."""

from __future__ import annotations

from functools import wraps

from flask import g, jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models.user import User


def _load_current_active_user() -> User | None:
    """Verify JWT and fetch the current active user directly from the database."""
    verify_jwt_in_request()
    raw_identity = get_jwt_identity()
    try:
        user_id = int(raw_identity)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return None

    g.current_user = user
    return user


def login_required(fn):
    """Require a valid JWT cookie and active user in the database."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_active_user()
        if user is None:
            return jsonify({"error": "Authentication required"}), 401
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    """Require an authenticated user whose current database role is 'admin'."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_active_user()
        if user is None:
            return jsonify({"error": "Authentication required"}), 401
        if user.role != "admin":
            return jsonify({"error": "Admin access required"}), 403
        return fn(*args, **kwargs)

    return wrapper
