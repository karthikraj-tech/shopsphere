"""Health-check blueprint."""

from __future__ import annotations

from flask import Blueprint, jsonify

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Return service liveness without querying the database."""
    return jsonify({"status": "ok"}), 200
