"""Shared pytest fixtures for fast SQLite tests."""

from __future__ import annotations

import pytest
from sqlalchemy.pool import StaticPool

from app import create_app
from app.extensions import db as _db, limiter


@pytest.fixture()
def app():
    """Create a Flask test app backed by an isolated in-memory SQLite database."""
    test_app = create_app(
        "testing",
        config_override={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {
                "pool_pre_ping": True,
                "poolclass": StaticPool,
            },
        },
    )
    with test_app.app_context():
        limiter.reset()
        _db.create_all()
        yield test_app
        _db.session.remove()
        _db.drop_all()
        limiter.reset()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture()
def db(app):
    """Database session inside app context."""
    return _db
