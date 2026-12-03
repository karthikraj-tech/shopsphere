"""PostgreSQL concurrency tests using a separate disposable TEST_DATABASE_URL.

Refuses to run against the development or production database.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import urlsplit

import pytest
import sqlalchemy as sa
from werkzeug.security import generate_password_hash

from app import create_app
from app.config import normalize_database_url
from app.extensions import db as _db
from app.models import Address, Cart, CartItem, Category, Order, Product, User
from app.services.order_service import (
    OrderError,
    admin_update_order_status,
    cancel_order_by_user,
    checkout_cod,
)


def _assert_safe_disposable_pg_url() -> str:
    """Validate TEST_DATABASE_URL and refuse dev or production databases."""
    raw_test_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not raw_test_url:
        pytest.skip("TEST_DATABASE_URL is not set; skipping PostgreSQL concurrency tests.")

    normalized_test = normalize_database_url(raw_test_url)
    if not normalized_test.startswith("postgresql+psycopg://"):
        pytest.fail(
            "TEST_DATABASE_URL must be a PostgreSQL connection string for concurrency tests."
        )

    if os.environ.get("FLASK_ENV", "").strip().lower() == "production":
        pytest.fail("Refusing to run concurrency tests when FLASK_ENV=production.")

    dev_or_prod_url = os.environ.get("DATABASE_URL", "").strip()
    if dev_or_prod_url and normalize_database_url(dev_or_prod_url) == normalized_test:
        pytest.fail(
            "SAFETY REFUSAL: TEST_DATABASE_URL matches DATABASE_URL. "
            "Use a separate disposable test database."
        )

    parsed_db_name = urlsplit(normalized_test).path.lstrip("/").lower()
    if "prod" in parsed_db_name and "test" not in parsed_db_name:
        pytest.fail(
            f"SAFETY REFUSAL: Database name '{parsed_db_name}' looks like a production database."
        )

    return normalized_test


@pytest.fixture()
def pg_app():
    """Provision a clean disposable PostgreSQL schema for concurrency tests."""
    test_pg_url = _assert_safe_disposable_pg_url()
    app = create_app(
        "testing",
        config_override={"SQLALCHEMY_DATABASE_URI": test_pg_url},
    )
    with app.app_context():
        _db.drop_all()
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


def _setup_pg_users_and_product(*, stock: int) -> dict[str, int]:
    """Create two shoppers, an admin, addresses, and one product."""
    u1 = User(
        name="User 1",
        email="pguser1@example.com",
        password_hash=generate_password_hash("Password123!"),
        role="user",
    )
    u2 = User(
        name="User 2",
        email="pguser2@example.com",
        password_hash=generate_password_hash("Password123!"),
        role="user",
    )
    admin = User(
        name="PG Admin",
        email="pgadmin@example.com",
        password_hash=generate_password_hash("Password123!"),
        role="admin",
    )
    cat = Category(name="PG Tech", slug="pg-tech", is_active=True)
    _db.session.add_all([u1, u2, admin, cat])
    _db.session.flush()

    prod = Product(
        category_id=cat.id,
        name="Limited Laptop",
        slug="limited-laptop",
        sku="PG-LAP-1",
        price_paise=50000,
        stock=stock,
        is_active=True,
    )
    addr1 = Address(
        user_id=u1.id,
        full_name="User 1",
        phone="9999999991",
        line1="Street 1",
        city="Bengaluru",
        state="KA",
        postal_code="560001",
    )
    addr2 = Address(
        user_id=u2.id,
        full_name="User 2",
        phone="9999999992",
        line1="Street 2",
        city="Bengaluru",
        state="KA",
        postal_code="560002",
    )
    _db.session.add_all([prod, addr1, addr2])
    _db.session.flush()

    c1 = Cart(user_id=u1.id)
    c2 = Cart(user_id=u2.id)
    _db.session.add_all([c1, c2])
    _db.session.flush()

    _db.session.add_all(
        [
            CartItem(cart_id=c1.id, product_id=prod.id, quantity=1),
            CartItem(cart_id=c2.id, product_id=prod.id, quantity=1),
        ]
    )
    _db.session.commit()
    return {
        "u1": u1.id,
        "u2": u2.id,
        "admin": admin.id,
        "addr1": addr1.id,
        "addr2": addr2.id,
        "prod": prod.id,
    }


def test_pg_concurrent_last_item_checkout_prevents_overselling(pg_app):
    """Two users racing for the last 1 unit: exactly one succeeds and stock stays 0."""
    ids = _setup_pg_users_and_product(stock=1)
    barrier = Barrier(2)

    def attempt(uid: int, aid: int, key: str):
        with pg_app.app_context():
            barrier.wait()
            try:
                detail, created = checkout_cod(
                    user_id=uid,
                    address_id=aid,
                    payment_method="cod",
                    idempotency_key=key,
                )
                return ("ok", created, detail["order"]["order_number"])
            except OrderError as exc:
                return ("err", exc.status_code, exc.message)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt, ids["u1"], ids["addr1"], "race-u1")
        f2 = pool.submit(attempt, ids["u2"], ids["addr2"], "race-u2")
        results = [f1.result(), f2.result()]

    successes = [r for r in results if r[0] == "ok"]
    failures = [r for r in results if r[0] == "err"]
    assert len(successes) == 1
    assert len(failures) == 1
    assert failures[0][1] == 409

    _db.session.expire_all()
    assert _db.session.get(Product, ids["prod"]).stock == 0
    assert _db.session.scalar(sa.select(sa.func.count(Order.id))) == 1


@pytest.mark.parametrize("initial_stock", [1, 5])
def test_pg_concurrent_identical_idempotent_requests(pg_app, initial_stock):
    """Two identical checkout requests arriving together create one order and deduct stock once."""
    ids = _setup_pg_users_and_product(stock=initial_stock)
    barrier = Barrier(2)

    def attempt():
        with pg_app.app_context():
            barrier.wait()
            detail, created = checkout_cod(
                user_id=ids["u1"],
                address_id=ids["addr1"],
                payment_method="cod",
                idempotency_key="same-concurrent-key",
            )
            return created, detail["order"]["order_number"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt)
        f2 = pool.submit(attempt)
        res1, res2 = f1.result(), f2.result()

    assert res1[1] == res2[1]  # same order_number returned to both
    assert sorted([res1[0], res2[0]]) == [False, True]

    _db.session.expire_all()
    assert _db.session.get(Product, ids["prod"]).stock == initial_stock - 1
    assert _db.session.scalar(sa.select(sa.func.count(Order.id))) == 1


def test_pg_concurrent_double_cancel_restores_stock_once(pg_app):
    """Two simultaneous cancel requests restore stock exactly once."""
    ids = _setup_pg_users_and_product(stock=3)
    detail, _ = checkout_cod(
        user_id=ids["u1"],
        address_id=ids["addr1"],
        payment_method="cod",
        idempotency_key="cancel-race-order",
    )
    order_number = detail["order"]["order_number"]
    assert _db.session.get(Product, ids["prod"]).stock == 2

    barrier = Barrier(2)

    def attempt_cancel():
        with pg_app.app_context():
            barrier.wait()
            try:
                res = cancel_order_by_user(
                    order_number=order_number,
                    user_id=ids["u1"],
                    note="Parallel cancel",
                )
                return ("ok", res["order"]["status"])
            except OrderError as exc:
                return ("err", exc.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt_cancel)
        f2 = pool.submit(attempt_cancel)
        results = [f1.result(), f2.result()]

    assert sorted(r[0] for r in results) == ["err", "ok"]
    _db.session.expire_all()
    assert _db.session.get(Product, ids["prod"]).stock == 3


def test_pg_concurrent_admin_status_changes_allow_only_one(pg_app):
    """Two competing admin status updates on the same order allow only one winner."""
    ids = _setup_pg_users_and_product(stock=3)
    detail, _ = checkout_cod(
        user_id=ids["u1"],
        address_id=ids["addr1"],
        payment_method="cod",
        idempotency_key="admin-race-order",
    )
    order_number = detail["order"]["order_number"]
    barrier = Barrier(2)

    def attempt_status(target_status: str):
        with pg_app.app_context():
            barrier.wait()
            try:
                res = admin_update_order_status(
                    order_number=order_number,
                    to_status=target_status,
                    admin_user_id=ids["admin"],
                )
                return ("ok", res["order"]["status"])
            except OrderError as exc:
                return ("err", exc.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt_status, "confirmed")
        f2 = pool.submit(attempt_status, "cancelled")
        results = [f1.result(), f2.result()]

    ok_results = [r for r in results if r[0] == "ok"]
    err_results = [r for r in results if r[0] == "err"]
    assert len(ok_results) == 1
    assert len(err_results) == 1
    assert err_results[0][1] == 409
