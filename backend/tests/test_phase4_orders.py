"""Phase 4 tests: cart, addresses, COD checkout, rollback, idempotency, orders, and admin transitions."""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Category, Order, Product, User


def _csrf(client) -> str:
    cookie = client.get_cookie("csrf_access_token")
    assert cookie is not None
    return cookie.value


def _register_and_login(client, email: str, name: str = "Shopper") -> User:
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "Password123!"},
    )
    assert res.status_code == 201
    return db.session.scalar(db.select(User).where(User.email == email.lower()))


def _login_existing(client, email: str) -> None:
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert res.status_code == 200


def _create_admin(email: str = "admin@example.com") -> User:
    admin = User(
        name="Admin",
        email=email,
        password_hash=generate_password_hash("Password123!"),
        role="admin",
        is_active=True,
    )
    db.session.add(admin)
    db.session.commit()
    return admin


def _seed_two_products() -> tuple[Product, Product]:
    cat = Category(name="Electronics", slug="electronics", is_active=True)
    db.session.add(cat)
    db.session.flush()

    p1 = Product(
        category_id=cat.id,
        name="Mouse",
        slug="mouse",
        sku="SKU-MOUSE",
        price_paise=20000,  # ₹200
        stock=5,
        is_active=True,
    )
    p2 = Product(
        category_id=cat.id,
        name="Keyboard",
        slug="keyboard",
        sku="SKU-KEYB",
        price_paise=40000,  # ₹400
        stock=1,
        is_active=True,
    )
    db.session.add_all([p1, p2])
    db.session.commit()
    return p1, p2


def _create_address(client, label_name: str = "Alice") -> int:
    res = client.post(
        "/api/addresses",
        json={
            "full_name": label_name,
            "phone": "9876543210",
            "line1": "12 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
            "is_default": True,
        },
        headers={"X-CSRF-TOKEN": _csrf(client)},
    )
    assert res.status_code == 201
    return res.get_json()["address"]["id"]


def test_cart_crud_and_idempotent_merge_caps_quantities(client):
    """Cart add/update/remove work and merge caps at stock + per-item limit safely on repeat."""
    p1, p2 = _seed_two_products()
    # Add a third high-stock product to test MAX_CART_ITEM_QTY (10)
    p3 = Product(
        category_id=p1.category_id,
        name="Cable",
        slug="cable",
        sku="SKU-CABLE",
        price_paise=10000,
        stock=50,
        is_active=True,
    )
    db.session.add(p3)
    db.session.commit()

    _register_and_login(client, "alice@example.com")
    csrf = _csrf(client)

    # Add 2 of p1, 3 of p3
    assert (
        client.post(
            "/api/cart/items",
            json={"product_id": p1.id, "quantity": 2},
            headers={"X-CSRF-TOKEN": csrf},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/cart/items",
            json={"product_id": p3.id, "quantity": 3},
            headers={"X-CSRF-TOKEN": csrf},
        ).status_code
        == 201
    )

    # Merge guest cart: p1 (+4 => 6, capped at stock 5), p2 (+2 => capped at stock 1), p3 (+9 => 12, capped at limit 10)
    merge1 = client.post(
        "/api/cart/merge",
        json={
            "merge_key": "merge-abc-1",
            "items": [
                {"product_id": p1.id, "quantity": 4},
                {"product_id": p2.id, "quantity": 2},
                {"product_id": p3.id, "quantity": 9},
            ],
        },
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert merge1.status_code == 200
    body1 = merge1.get_json()
    assert body1["merged"] is True
    qty_map = {item["product_id"]: item["quantity"] for item in body1["cart"]["items"]}
    assert qty_map == {p1.id: 5, p2.id: 1, p3.id: 10}

    # Repeat exact same merge_key -> must not change quantities
    merge2 = client.post(
        "/api/cart/merge",
        json={
            "merge_key": "merge-abc-1",
            "items": [{"product_id": p1.id, "quantity": 1}],
        },
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert merge2.status_code == 200
    assert merge2.get_json()["merged"] is False
    qty_map2 = {
        item["product_id"]: item["quantity"] for item in merge2.get_json()["cart"]["items"]
    }
    assert qty_map2 == {p1.id: 5, p2.id: 1, p3.id: 10}

    # Update quantity & remove
    patch_res = client.patch(
        f"/api/cart/items/{p1.id}",
        json={"quantity": 2},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert patch_res.status_code == 200
    del_res = client.delete(
        f"/api/cart/items/{p2.id}",
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert del_res.status_code == 200
    assert len(del_res.get_json()["cart"]["items"]) == 2


def test_address_crud_and_ownership(client):
    """Users can CRUD their own addresses but cannot view or mutate another user's address."""
    _register_and_login(client, "alice@example.com", "Alice")
    addr_id = _create_address(client, "Alice")
    assert len(client.get("/api/addresses").get_json()["addresses"]) == 1

    # Register Bob (switches cookie session to Bob)
    _register_and_login(client, "bob@example.com", "Bob")
    bob_csrf = _csrf(client)
    assert client.get("/api/addresses").get_json()["addresses"] == []
    assert (
        client.patch(
            f"/api/addresses/{addr_id}",
            json={"city": "Mumbai"},
            headers={"X-CSRF-TOKEN": bob_csrf},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/addresses/{addr_id}",
            headers={"X-CSRF-TOKEN": bob_csrf},
        ).status_code
        == 404
    )


def test_checkout_totals_snapshots_and_free_shipping(client):
    """Server calculates shipping (4900 below 49900, 0 at >= 49900), saves snapshots, clears cart."""
    p1, p2 = _seed_two_products()
    _register_and_login(client, "alice@example.com")
    csrf = _csrf(client)
    addr_id = _create_address(client)

    # Order 1: 1 x Mouse (20000 paise) -> shipping 4900 -> total 24900
    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )
    res1 = client.post(
        "/api/orders/checkout",
        json={"address_id": addr_id, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "checkout-1"},
    )
    assert res1.status_code == 201
    o1 = res1.get_json()
    assert o1["order"]["subtotal_paise"] == 20000
    assert o1["order"]["shipping_paise"] == 4900
    assert o1["order"]["total_paise"] == 24900
    assert o1["order"]["shipping_address"]["city"] == "Bengaluru"
    assert o1["items"][0]["product_name"] == "Mouse"
    assert o1["items"][0]["unit_price_paise"] == 20000
    assert o1["history"][0]["to_status"] == "placed"
    assert client.get("/api/cart").get_json()["cart"]["items"] == []

    # Mutate product price & name and address city; order snapshot must remain immutable
    p1_db = db.session.get(Product, p1.id)
    p1_db.price_paise = 99900
    p1_db.name = "Mouse V2"
    db.session.commit()
    client.patch(
        f"/api/addresses/{addr_id}",
        json={"city": "Delhi"},
        headers={"X-CSRF-TOKEN": csrf},
    )
    detail = client.get(f"/api/orders/{o1['order']['order_number']}").get_json()
    assert detail["items"][0]["product_name"] == "Mouse"
    assert detail["items"][0]["unit_price_paise"] == 20000
    assert detail["order"]["shipping_address"]["city"] == "Bengaluru"

    # Order 2: 1 x Keyboard (40000) + 1 x Mouse V2 (99900) >= 49900 -> free shipping (0)
    # Also takes the exact last unit of Keyboard (stock 1 -> 0).
    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )
    client.post(
        "/api/cart/items",
        json={"product_id": p2.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )
    res2 = client.post(
        "/api/orders/checkout",
        json={"address_id": addr_id, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "checkout-2"},
    )
    assert res2.status_code == 201
    o2 = res2.get_json()
    assert o2["order"]["shipping_paise"] == 0
    assert o2["order"]["total_paise"] == 139900
    assert db.session.get(Product, p2.id).stock == 0


def test_checkout_rollback_on_partial_stock_failure_and_price_change(client):
    """If second item fails stock check, first item's stock rolls back completely; price changes return 409."""
    p1, p2 = _seed_two_products()  # p1 stock=5, p2 stock=1
    _register_and_login(client, "alice@example.com")
    csrf = _csrf(client)
    addr_id = _create_address(client)

    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 2},
        headers={"X-CSRF-TOKEN": csrf},
    )
    client.post(
        "/api/cart/items",
        json={"product_id": p2.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )

    # Price changed since user reviewed order -> 409
    price_changed = client.post(
        "/api/orders/checkout",
        json={
            "address_id": addr_id,
            "payment_method": "cod",
            "expected_total_paise": 70000,
        },
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "price-check-1"},
    )
    assert price_changed.status_code == 409
    assert db.session.get(Product, p1.id).stock == 5

    # Drop p2 stock to 0 behind the scenes so item 2 fails after item 1 runs in the transaction
    p2_db = db.session.get(Product, p2.id)
    p2_db.stock = 0
    db.session.commit()

    fail_res = client.post(
        "/api/orders/checkout",
        json={"address_id": addr_id, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "rollback-1"},
    )
    assert fail_res.status_code == 409
    err_body = fail_res.get_json()
    assert err_body["item"]["product_id"] == p2.id
    assert err_body["item"]["available_stock"] == 0

    # Critical: p1 stock MUST still be 5 (rolled back), cart intact, zero orders created
    assert db.session.get(Product, p1.id).stock == 5
    assert len(client.get("/api/cart").get_json()["cart"]["items"]) == 2
    assert db.session.query(Order).count() == 0


def test_checkout_idempotency_replay_and_mismatch_conflict(client):
    """Same key + same data returns original order; same key + different data returns 409."""
    p1, _ = _seed_two_products()
    _register_and_login(client, "alice@example.com")
    csrf = _csrf(client)
    addr1 = _create_address(client, "Addr 1")
    addr2 = _create_address(client, "Addr 2")

    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )

    first = client.post(
        "/api/orders/checkout",
        json={"address_id": addr1, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "same-key"},
    )
    assert first.status_code == 201
    order_number = first.get_json()["order"]["order_number"]

    # Replay with identical data returns original order (200) and doesn't deduct stock again
    replay = client.post(
        "/api/orders/checkout",
        json={"address_id": addr1, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "same-key"},
    )
    assert replay.status_code == 200
    assert replay.get_json()["order"]["order_number"] == order_number
    assert db.session.get(Product, p1.id).stock == 4

    # Same key with different address_id returns 409
    mismatch = client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": csrf},
    )
    assert mismatch.status_code == 201
    diff_addr = client.post(
        "/api/orders/checkout",
        json={"address_id": addr2, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": csrf, "Idempotency-Key": "same-key"},
    )
    assert diff_addr.status_code == 409


def test_order_ownership_double_cancel_and_admin_transitions(client):
    """Another user gets 404; double cancel restores stock once; admin transitions enforce courier & COD paid."""
    p1, _ = _seed_two_products()  # p1 stock=5
    _create_admin("admin@example.com")

    # Alice places two orders
    _register_and_login(client, "alice@example.com", "Alice")
    alice_csrf = _csrf(client)
    addr_id = _create_address(client, "Alice")

    # Order A (2 units of p1 -> stock 3)
    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 2},
        headers={"X-CSRF-TOKEN": alice_csrf},
    )
    ord_a = client.post(
        "/api/orders/checkout",
        json={"address_id": addr_id, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": alice_csrf, "Idempotency-Key": "ord-a"},
    ).get_json()["order"]["order_number"]

    # Order B (1 unit of p1 -> stock 2)
    client.post(
        "/api/cart/items",
        json={"product_id": p1.id, "quantity": 1},
        headers={"X-CSRF-TOKEN": alice_csrf},
    )
    ord_b = client.post(
        "/api/orders/checkout",
        json={"address_id": addr_id, "payment_method": "cod"},
        headers={"X-CSRF-TOKEN": alice_csrf, "Idempotency-Key": "ord-b"},
    ).get_json()["order"]["order_number"]
    assert db.session.get(Product, p1.id).stock == 2

    # Bob cannot view or cancel Alice's order (404)
    _register_and_login(client, "bob@example.com", "Bob")
    bob_csrf = _csrf(client)
    assert client.get(f"/api/orders/{ord_a}").status_code == 404
    assert (
        client.post(
            f"/api/orders/{ord_a}/cancel",
            headers={"X-CSRF-TOKEN": bob_csrf},
        ).status_code
        == 404
    )

    # Alice cancels Order A twice -> first succeeds (stock 2 -> 4), second returns 409 (stock stays 4)
    _login_existing(client, "alice@example.com")
    alice_csrf = _csrf(client)
    cancel1 = client.post(
        f"/api/orders/{ord_a}/cancel",
        json={"note": "Changed mind"},
        headers={"X-CSRF-TOKEN": alice_csrf},
    )
    assert cancel1.status_code == 200
    assert cancel1.get_json()["order"]["status"] == "cancelled"
    assert db.session.get(Product, p1.id).stock == 4

    cancel2 = client.post(
        f"/api/orders/{ord_a}/cancel",
        headers={"X-CSRF-TOKEN": alice_csrf},
    )
    assert cancel2.status_code == 409
    assert db.session.get(Product, p1.id).stock == 4

    # Admin transitions Order B: invalid jump placed -> shipped rejected (409)
    _login_existing(client, "admin@example.com")
    admin_csrf = _csrf(client)
    assert (
        client.patch(
            f"/api/admin/orders/{ord_b}/status",
            json={"status": "shipped", "courier_name": "BlueDart", "tracking_number": "BD123"},
            headers={"X-CSRF-TOKEN": admin_csrf},
        ).status_code
        == 409
    )

    # placed -> confirmed -> packed
    assert (
        client.patch(
            f"/api/admin/orders/{ord_b}/status",
            json={"status": "confirmed"},
            headers={"X-CSRF-TOKEN": admin_csrf},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/admin/orders/{ord_b}/status",
            json={"status": "packed"},
            headers={"X-CSRF-TOKEN": admin_csrf},
        ).status_code
        == 200
    )

    # Alice cannot cancel once packed (409)
    _login_existing(client, "alice@example.com")
    assert (
        client.post(
            f"/api/orders/{ord_b}/cancel",
            headers={"X-CSRF-TOKEN": _csrf(client)},
        ).status_code
        == 409
    )

    # Admin ships (requires courier & tracking_number) and delivers COD order (becomes paid)
    _login_existing(client, "admin@example.com")
    admin_csrf = _csrf(client)
    missing_ship = client.patch(
        f"/api/admin/orders/{ord_b}/status",
        json={"status": "shipped"},
        headers={"X-CSRF-TOKEN": admin_csrf},
    )
    assert missing_ship.status_code == 400

    shipped = client.patch(
        f"/api/admin/orders/{ord_b}/status",
        json={
            "status": "shipped",
            "courier_name": "Delhivery",
            "tracking_number": "DLV-998877",
        },
        headers={"X-CSRF-TOKEN": admin_csrf},
    )
    assert shipped.status_code == 200
    assert shipped.get_json()["order"]["tracking_number"] == "DLV-998877"

    delivered = client.patch(
        f"/api/admin/orders/{ord_b}/status",
        json={"status": "delivered"},
        headers={"X-CSRF-TOKEN": admin_csrf},
    )
    assert delivered.status_code == 200
    assert delivered.get_json()["order"]["status"] == "delivered"
    assert delivered.get_json()["order"]["payment_status"] == "paid"
