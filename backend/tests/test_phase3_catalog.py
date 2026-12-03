"""Phase 3 tests: public catalog, admin CRUD, atomic stock, audit logs, image URLs, and seed-demo."""

from __future__ import annotations

import sqlalchemy as sa
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import AuditLog, Category, Product, User


def _csrf(client) -> str:
    cookie = client.get_cookie("csrf_access_token")
    assert cookie is not None
    return cookie.value


def _login_as_admin(client, email: str = "admin@example.com") -> User:
    admin = User(
        name="Admin",
        email=email,
        password_hash=generate_password_hash("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    db.session.add(admin)
    db.session.commit()

    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert res.status_code == 200
    return admin


def _login_as_user(client, email: str = "user@example.com") -> User:
    res = client.post(
        "/api/auth/register",
        json={"name": "Shopper", "email": email, "password": "UserPass123!"},
    )
    assert res.status_code == 201
    return db.session.scalar(db.select(User).where(User.email == email))


def test_admin_catalog_requires_admin_role(client):
    """Anonymous gets 401 and normal User gets 403 on admin catalog routes."""
    assert client.get("/api/admin/categories").status_code == 401
    assert client.get("/api/admin/products").status_code == 401

    _login_as_user(client)
    csrf = _csrf(client)
    assert client.get("/api/admin/categories").status_code == 403
    assert (
        client.post(
            "/api/admin/categories",
            json={"name": "Test"},
            headers={"X-CSRF-TOKEN": csrf},
        ).status_code
        == 403
    )


def test_admin_category_and_product_lifecycle_and_public_visibility(client):
    """Create, edit, deactivate, and reactivate categories and products."""
    _login_as_admin(client)
    csrf = _csrf(client)

    # Create category
    cat_res = client.post(
        "/api/admin/categories",
        json={"name": "Audio Gear", "description": "Headphones and speakers"},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert cat_res.status_code == 201
    cat = cat_res.get_json()["category"]
    assert cat["slug"] == "audio-gear"

    # Create product
    prod_res = client.post(
        "/api/admin/products",
        json={
            "category_id": cat["id"],
            "name": "Studio Headphones",
            "sku": "aud-100",
            "price_paise": 299900,
            "stock": 8,
            "image_url": "/images/demo/electronics.svg",
            "description": "Closed-back studio headphones",
        },
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert prod_res.status_code == 201
    prod = prod_res.get_json()["product"]
    assert prod["sku"] == "AUD-100"
    assert prod["slug"] == "studio-headphones"

    # Visible on public API
    assert client.get("/api/categories").get_json()["categories"][0]["slug"] == "audio-gear"
    assert client.get("/api/products/studio-headphones").status_code == 200

    # Deactivate product -> hidden on public API, still visible in admin API
    deact_res = client.patch(
        f"/api/admin/products/{prod['id']}",
        json={"is_active": False},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert deact_res.status_code == 200
    assert deact_res.get_json()["product"]["is_active"] is False
    assert client.get("/api/products").get_json()["total"] == 0
    assert client.get("/api/products/studio-headphones").status_code == 404
    assert client.get("/api/admin/products").get_json()["total"] == 1

    # Reactivate product -> visible again
    react_res = client.patch(
        f"/api/admin/products/{prod['id']}",
        json={"is_active": True},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert react_res.status_code == 200
    assert client.get("/api/products/studio-headphones").status_code == 200

    # Deactivate category -> hides its active products from public catalog too
    cat_deact = client.patch(
        f"/api/admin/categories/{cat['id']}",
        json={"is_active": False},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert cat_deact.status_code == 200
    assert len(client.get("/api/categories").get_json()["categories"]) == 0
    assert client.get("/api/products").get_json()["total"] == 0
    assert client.get("/api/products/studio-headphones").status_code == 404

    # Reactivate category
    cat_react = client.patch(
        f"/api/admin/categories/{cat['id']}",
        json={"is_active": True},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert cat_react.status_code == 200
    assert client.get("/api/products").get_json()["total"] == 1


def test_product_edit_cannot_overwrite_stock_and_atomic_stock_adjustments_audited(client):
    """PATCH product rejects stock edits; stock endpoint applies signed changes atomically and writes audit_logs."""
    _login_as_admin(client)
    csrf = _csrf(client)

    cat_id = client.post(
        "/api/admin/categories",
        json={"name": "Tech"},
        headers={"X-CSRF-TOKEN": csrf},
    ).get_json()["category"]["id"]

    prod = client.post(
        "/api/admin/products",
        json={
            "category_id": cat_id,
            "name": "USB Microphone",
            "sku": "MIC-1",
            "price_paise": 350000,
            "stock": 5,
            "image_url": "https://cdn.example.com/mic.png",
        },
        headers={"X-CSRF-TOKEN": csrf},
    ).get_json()["product"]

    # Normal edit must not overwrite stock
    bad_edit = client.patch(
        f"/api/admin/products/{prod['id']}",
        json={"name": "USB Mic Pro", "stock": 999},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert bad_edit.status_code == 400
    assert db.session.get(Product, prod["id"]).stock == 5

    # Valid edit without stock works and writes audit log
    ok_edit = client.patch(
        f"/api/admin/products/{prod['id']}",
        json={"name": "USB Mic Pro", "price_paise": 375000},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert ok_edit.status_code == 200
    assert ok_edit.get_json()["product"]["stock"] == 5

    # Stock adjustment: +10
    add_res = client.post(
        f"/api/admin/products/{prod['id']}/stock",
        json={"delta": 10, "reason": "Supplier restock batch #42"},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert add_res.status_code == 200
    assert add_res.get_json()["product"]["stock"] == 15

    # Stock adjustment: -12 -> leaves 3 (low stock!)
    sub_res = client.post(
        f"/api/admin/products/{prod['id']}/stock",
        json={"delta": -12, "reason": "Damaged units removed"},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert sub_res.status_code == 200
    assert sub_res.get_json()["product"]["stock"] == 3

    # Stock adjustment that would go below zero -> 409 and stock stays 3
    neg_res = client.post(
        f"/api/admin/products/{prod['id']}/stock",
        json={"delta": -4, "reason": "Over-deduction test"},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert neg_res.status_code == 409
    assert db.session.get(Product, prod["id"]).stock == 3

    # Zero delta or missing reason rejected with 400
    assert (
        client.post(
            f"/api/admin/products/{prod['id']}/stock",
            json={"delta": 0, "reason": "No change"},
            headers={"X-CSRF-TOKEN": csrf},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/admin/products/{prod['id']}/stock",
            json={"delta": 1, "reason": ""},
            headers={"X-CSRF-TOKEN": csrf},
        ).status_code
        == 400
    )

    # Low-stock endpoint picks up stock=3 at default threshold 5
    low_res = client.get("/api/admin/products/low-stock")
    assert low_res.status_code == 200
    assert low_res.get_json()["threshold"] == 5
    assert len(low_res.get_json()["items"]) == 1

    # Threshold=2 excludes stock=3
    assert len(client.get("/api/admin/products/low-stock?threshold=2").get_json()["items"]) == 0

    # Audit logs recorded create, update, and both successful stock adjustments
    logs_res = client.get(f"/api/admin/audit-logs?entity_type=product&entity_id={prod['id']}")
    assert logs_res.status_code == 200
    actions = [entry["action"] for entry in logs_res.get_json()["items"]]
    assert "product.create" in actions
    assert "product.update" in actions
    assert actions.count("product.stock_adjust") == 2

    stock_logs = db.session.scalars(
        db.select(AuditLog)
        .where(AuditLog.entity_id == prod["id"], AuditLog.action == "product.stock_adjust")
        .order_by(AuditLog.id.asc())
    ).all()
    assert stock_logs[0].details["delta"] == 10
    assert stock_logs[0].details["new_stock"] == 15
    assert stock_logs[1].details["reason"] == "Damaged units removed"


def test_image_url_validation_without_fetching(client):
    """Only https:// and local /images/ paths are accepted; unsafe schemes are rejected without network calls."""
    _login_as_admin(client)
    csrf = _csrf(client)

    cat_id = client.post(
        "/api/admin/categories",
        json={"name": "Gadgets"},
        headers={"X-CSRF-TOKEN": csrf},
    ).get_json()["category"]["id"]

    invalid_urls = [
        "http://example.com/item.png",
        "javascript:alert(1)",
        "data:image/png;base64,AAAA",
        "/images/../etc/passwd",
        "/static/item.png",
        "//evil.example.com/img.png",
    ]
    for idx, bad_url in enumerate(invalid_urls):
        res = client.post(
            "/api/admin/products",
            json={
                "category_id": cat_id,
                "name": f"Bad Img {idx}",
                "sku": f"BAD-{idx}",
                "price_paise": 1000,
                "stock": 1,
                "image_url": bad_url,
            },
            headers={"X-CSRF-TOKEN": csrf},
        )
        assert res.status_code == 400, f"Expected 400 for {bad_url}"

    # Unreachable https:// URL succeeds immediately because server never fetches image URLs
    ok_https = client.post(
        "/api/admin/products",
        json={
            "category_id": cat_id,
            "name": "Offline HTTPS Item",
            "sku": "HTTPS-1",
            "price_paise": 1000,
            "stock": 1,
            "image_url": "https://nonexistent.invalid/product.png",
        },
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert ok_https.status_code == 201


def test_public_search_filters_sorting_allowlist_and_pagination(client, app):
    """Search, filters, allowlisted sort fields, and capped pagination work as specified."""
    runner = app.test_cli_runner()
    seed_res = runner.invoke(args=["seed-demo"])
    assert seed_res.exit_code == 0

    # All 25 seeded products returned with pagination capped at MAX_PAGE_SIZE (50)
    all_res = client.get("/api/products?per_page=999")
    assert all_res.status_code == 200
    body = all_res.get_json()
    assert body["per_page"] == 50
    assert body["total"] == 25
    assert len(body["items"]) == 25

    # Category filter
    elec = client.get("/api/products?category=electronics").get_json()
    assert elec["total"] == 5

    # Price filter
    mid = client.get("/api/products?min_price=50000&max_price=100000").get_json()
    assert mid["total"] > 0
    assert all(50000 <= p["price_paise"] <= 100000 for p in mid["items"])

    # Invalid price range
    assert client.get("/api/products?min_price=100000&max_price=50000").status_code == 400

    # in_stock filter (seed has 2 products with stock == 0)
    in_stock = client.get("/api/products?in_stock=true").get_json()
    assert in_stock["total"] == 23
    out_of_stock = client.get("/api/products?in_stock=false").get_json()
    assert out_of_stock["total"] == 2

    # Search q (by name or SKU) + wildcard escaping
    q_res = client.get("/api/products?q=keyboard").get_json()
    assert q_res["total"] == 1
    assert q_res["items"][0]["sku"] == "ELC-002"
    pct_res = client.get("/api/products?q=%25").get_json()
    # Only FSH-002 ("100% combed cotton...") contains a literal '%', proving '%' is escaped.
    assert pct_res["total"] == 1
    assert pct_res["items"][0]["sku"] == "FSH-002"
    assert client.get("/api/products?q=%25%25").get_json()["total"] == 0

    # Sorting: price_asc and name_asc
    price_asc = client.get("/api/products?sort=price_asc&per_page=5").get_json()["items"]
    prices = [p["price_paise"] for p in price_asc]
    assert prices == sorted(prices)

    name_asc = client.get("/api/products?sort=name_asc&per_page=5").get_json()["items"]
    names = [p["name"] for p in name_asc]
    assert names == sorted(names)

    # Disallowed sort field rejected with 400
    bad_sort = client.get("/api/products?sort=stock_desc")
    assert bad_sort.status_code == 400


def test_cli_seed_demo_is_idempotent_and_preserves_stock(app):
    """Running seed-demo twice does not create duplicates or reset modified stock."""
    runner = app.test_cli_runner()

    res1 = runner.invoke(args=["seed-demo"])
    assert res1.exit_code == 0
    assert "5 categories created, 25 products created" in res1.output

    # Modify stock of one seeded product
    product = db.session.scalar(db.select(Product).where(Product.sku == "ELC-001"))
    assert product is not None
    original_stock = product.stock
    product.stock = 7
    db.session.commit()

    # Run seed-demo again
    res2 = runner.invoke(args=["seed-demo"])
    assert res2.exit_code == 0
    assert "0 categories created, 0 products created" in res2.output

    assert db.session.scalar(sa.select(sa.func.count(Category.id))) == 5
    assert db.session.scalar(sa.select(sa.func.count(Product.id))) == 25

    db.session.refresh(product)
    assert product.stock == 7
    assert original_stock != 7
