"""Authentication blueprint: register, login, logout, and current user."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
)

from app.extensions import limiter
from app.services.auth_service import (
    AuthConflictError,
    authenticate_user,
    register_customer,
)
from app.utils.decorators import login_required
from app.utils.validators import (
    normalize_email,
    validate_email,
    validate_name,
    validate_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _json_body() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


@auth_bp.post("/register")
@limiter.limit(lambda: current_app.config["AUTH_REGISTER_RATE_LIMIT"])
def register():
    """Register a new standard User and set HttpOnly JWT + CSRF cookies."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    name, name_error = validate_name(data.get("name"))
    if name_error:
        return jsonify({"error": name_error}), 400

    email = normalize_email(data.get("email"))
    email_error = validate_email(email)
    if email_error:
        return jsonify({"error": email_error}), 400

    raw_password = data.get("password")
    password_error = validate_password(raw_password)
    if password_error:
        return jsonify({"error": password_error}), 400

    try:
        user = register_customer(name=name, email=email, password=raw_password)
    except AuthConflictError as exc:
        return jsonify({"error": str(exc)}), 409

    token = create_access_token(identity=str(user.id))
    response = jsonify({"user": user.to_dict()})
    set_access_cookies(response, token)
    return response, 201


@auth_bp.post("/login")
@limiter.limit(lambda: current_app.config["AUTH_LOGIN_RATE_LIMIT"])
def login():
    """Authenticate an active user and set HttpOnly JWT + CSRF cookies."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    email = normalize_email(data.get("email"))
    password = data.get("password") if isinstance(data.get("password"), str) else ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = authenticate_user(email=email, password=password)
    if user is None:
        return jsonify({"error": "Invalid email or password."}), 401

    token = create_access_token(identity=str(user.id))
    response = jsonify({"user": user.to_dict()})
    set_access_cookies(response, token)
    return response, 200


@auth_bp.post("/logout")
@jwt_required()
def logout():
    """Clear JWT and CSRF cookies for the current session."""
    response = jsonify({"message": "Logged out successfully."})
    unset_jwt_cookies(response)
    return response, 200


@auth_bp.get("/me")
@login_required
def me():
    """Return the authenticated user's profile from the database."""
    return jsonify({"user": g.current_user.to_dict()}), 200
