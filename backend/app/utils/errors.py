"""Centralized JSON error handlers (never return stack traces)."""

from __future__ import annotations

from flask import Flask, jsonify
from flask_jwt_extended.exceptions import CSRFError
from werkzeug.exceptions import HTTPException


def register_error_handlers(app: Flask) -> None:
    """Register JSON error responses for HTTP, CSRF, and unexpected errors."""

    @app.errorhandler(CSRFError)
    def handle_csrf_error(exc: CSRFError):
        return jsonify({"error": str(exc) or "Missing or invalid CSRF token"}), 401

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        if exc.code == 429:
            return jsonify({"error": "Too many requests. Please try again later."}), 429
        return jsonify({"error": exc.description or exc.name}), exc.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc: Exception):
        app.logger.exception("Unhandled server exception: %s", type(exc).__name__)
        return jsonify({"error": "Internal server error"}), 500
