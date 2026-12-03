"""Phase 1 tests: config, health check, schema constraints, and delete protection."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.config import BaseConfig, normalize_database_url
from app.models import (
    Cart,
    CartItem,
    Category,
    Order,
    OrderItem,
    Product,
    User,
)


def test_health_returns_ok_without_db(client, monkeypatch):
    """GET /api/health returns {"status": "ok"} without querying the database."""
    from app.extensions import db

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("Health check must not query the database")

    monkeypatch.setattr(db.session, "execute", fail_if_called)

    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_database_url_normalization_and_pool_pre_ping():
    """postgresql:// URLs normalize to postgresql+psycopg:// and pool_pre_ping is enabled."""
    assert (
        normalize_database_url("postgresql://user:pass@host/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host/db?sslmode=require"
    )
    assert BaseConfig.SQLALCHEMY_ENGINE_OPTIONS.get("pool_pre_ping") is True


def test_dotenv_does_not_override_existing_terminal_env(tmp_path, monkeypatch):
    """load_dotenv(..., override=False) preserves terminal environment variables."""
    from dotenv import load_dotenv

    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql://from-dotenv/db\n", encoding="utf-8")

    monkeypatch.setenv("DATABASE_URL", "postgresql://from-terminal/db")
    load_dotenv(dotenv_path=Path(env_file), override=False)

    assert os.environ["DATABASE_URL"] == "postgresql://from-terminal/db"


def test_all_phase1_tables_created(app, db):
    """All 10 Phase 1 tables exist."""
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "categories",
        "products",
        "addresses",
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "order_status_history",
        "audit_logs",
    }
    assert expected.issubset(tables)


def test_product_check_constraints(db):
    """price_paise must be > 0 and stock must be >= 0."""
    cat = Category(name="Electronics", slug="electronics")
    db.session.add(cat)
    db.session.flush()

    bad_price = Product(
        category_id=cat.id,
        name="Zero Price",
        slug="zero-price",
        sku="SKU-0",
        price_paise=0,
        stock=5,
    )
    db.session.add(bad_price)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    cat = Category(name="Electronics", slug="electronics")
    db.session.add(cat)
    db.session.flush()

    bad_stock = Product(
        category_id=cat.id,
        name="Neg Stock",
        slug="neg-stock",
        sku="SKU-NEG",
        price_paise=1000,
        stock=-1,
    )
    db.session.add(bad_stock)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_cart_item_quantity_check_and_order_idempotency(db):
    """quantity must be > 0 and (user_id, idempotency_key) must be unique."""
    user = User(name="Alice", email="alice@example.com", password_hash="hashed")
    cat = Category(name="Books", slug="books")
    db.session.add_all([user, cat])
    db.session.flush()

    product = Product(
        category_id=cat.id,
        name="Python Book",
        slug="python-book",
        sku="BOOK-1",
        price_paise=49900,
        stock=10,
    )
    cart = Cart(user_id=user.id)
    db.session.add_all([product, cart])
    db.session.flush()

    bad_cart_item = CartItem(cart_id=cart.id, product_id=product.id, quantity=0)
    db.session.add(bad_cart_item)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    user = User(name="Alice", email="alice@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()

    o1 = Order(
        order_number="SS-1",
        user_id=user.id,
        idempotency_key="idem-1",
        status="placed",
        payment_method="cod",
        payment_status="unpaid",
        subtotal_paise=49900,
        shipping_paise=0,
        discount_paise=0,
        total_paise=49900,
        shipping_full_name="Alice",
        shipping_phone="9999999999",
        shipping_line1="123 Main St",
        shipping_city="Bengaluru",
        shipping_state="KA",
        shipping_postal_code="560001",
    )
    o2 = Order(
        order_number="SS-2",
        user_id=user.id,
        idempotency_key="idem-1",
        status="placed",
        payment_method="cod",
        payment_status="unpaid",
        subtotal_paise=49900,
        shipping_paise=0,
        discount_paise=0,
        total_paise=49900,
        shipping_full_name="Alice",
        shipping_phone="9999999999",
        shipping_line1="123 Main St",
        shipping_city="Bengaluru",
        shipping_state="KA",
        shipping_postal_code="560001",
    )
    db.session.add_all([o1, o2])
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_cannot_hard_delete_used_category_or_ordered_product(db):
    """Categories in use and ordered products must reject hard deletion."""
    user = User(name="Bob", email="bob@example.com", password_hash="hashed")
    cat = Category(name="Audio", slug="audio")
    db.session.add_all([user, cat])
    db.session.flush()

    product = Product(
        category_id=cat.id,
        name="Headphones",
        slug="headphones",
        sku="AUD-1",
        price_paise=199900,
        stock=3,
    )
    db.session.add(product)
    db.session.flush()

    order = Order(
        order_number="SS-100",
        user_id=user.id,
        idempotency_key="idem-100",
        status="placed",
        payment_method="cod",
        payment_status="unpaid",
        subtotal_paise=199900,
        shipping_paise=0,
        discount_paise=0,
        total_paise=199900,
        shipping_full_name="Bob",
        shipping_phone="8888888888",
        shipping_line1="45 Park Rd",
        shipping_city="Pune",
        shipping_state="MH",
        shipping_postal_code="411001",
    )
    db.session.add(order)
    db.session.flush()

    order_item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        product_name=product.name,
        product_sku=product.sku,
        unit_price_paise=product.price_paise,
        quantity=1,
        line_total_paise=product.price_paise,
    )
    db.session.add(order_item)
    db.session.commit()

    # Category in use cannot be hard deleted
    db.session.delete(cat)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # Ordered product cannot be hard deleted
    prod_refetched = db.session.get(Product, product.id)
    db.session.delete(prod_refetched)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
