"""Blueprint registration."""

from __future__ import annotations

from flask import Flask

from app.routes.addresses import addresses_bp
from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.cart import cart_bp
from app.routes.catalog import catalog_bp
from app.routes.health import health_bp
from app.routes.orders import orders_bp


def register_blueprints(app: Flask) -> None:
    """Register all active API blueprints."""
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(addresses_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(admin_bp)
