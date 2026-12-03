"""Phase 2 tests: authentication, JWT cookies, CSRF, roles, rate limits, and create-admin CLI."""

from __future__ import annotations

from app.extensions import db
from app.models import User


def _extract_csrf_token(client) -> str:
    """Read the csrf_access_token cookie from Flask's test client cookie jar."""
    cookie = client.get_cookie("csrf_access_token")
    assert cookie is not None, "Expected csrf_access_token cookie to be set"
    return cookie.value


def test_register_login_me_logout_success_and_cookie_flags(client):
    """Register, login, fetch /me, and logout with proper HttpOnly/SameSite/CSRF cookies."""
    reg = client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "  ALICE@Example.com ", "password": "Password123!"},
    )
    assert reg.status_code == 201
    user_data = reg.get_json()["user"]
    assert user_data["email"] == "alice@example.com"
    assert user_data["role"] == "user"
    assert "password_hash" not in user_data

    # Verify cookie security attributes on Set-Cookie headers
    set_cookies = reg.headers.getlist("Set-Cookie")
    access_cookie_header = next(h for h in set_cookies if h.startswith("access_token_cookie="))
    assert "HttpOnly" in access_cookie_header
    assert "SameSite=Lax" in access_cookie_header
    assert "Secure" not in access_cookie_header  # off for local HTTP / testing

    # /me works when authenticated
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["email"] == "alice@example.com"

    # Logout requires X-CSRF-TOKEN and clears cookies
    csrf = _extract_csrf_token(client)
    logout_res = client.post("/api/auth/logout", headers={"X-CSRF-TOKEN": csrf})
    assert logout_res.status_code == 200

    # /me fails after logout
    assert client.get("/api/auth/me").status_code == 401

    # Login works with normalized email
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@EXAMPLE.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["user"]["email"] == "alice@example.com"


def test_register_duplicate_email_returns_409(client):
    """Duplicate email (even with different casing/whitespace) returns 409."""
    res1 = client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Password123!"},
    )
    assert res1.status_code == 201

    res2 = client.post(
        "/api/auth/register",
        json={"name": "Alice 2", "email": "  ALICE@example.com ", "password": "Password123!"},
    )
    assert res2.status_code == 409


def test_login_wrong_password_returns_401(client):
    """Wrong password returns 401 without revealing user existence."""
    client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Password123!"},
    )
    res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert res.status_code == 401


def test_register_role_injection_always_creates_user(client):
    """Supplying role='admin' during registration must still create a standard 'user'."""
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Mallory",
            "email": "mallory@example.com",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert res.status_code == 201
    assert res.get_json()["user"]["role"] == "user"

    db_user = db.session.scalar(db.select(User).where(User.email == "mallory@example.com"))
    assert db_user is not None
    assert db_user.role == "user"


def test_anonymous_calling_protected_and_admin_routes_returns_401(client):
    """Anonymous callers get 401 on /api/auth/me and /api/admin/ping."""
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/ping").status_code == 401


def test_user_calling_admin_route_returns_403_and_db_role_checked(client):
    """Standard User gets 403; promoted Admin gets 200; demoted Admin gets 403 immediately."""
    client.post(
        "/api/auth/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "Password123!"},
    )
    assert client.get("/api/admin/ping").status_code == 403

    # Promote in DB without re-issuing JWT: admin_required reads DB role on each request.
    user = db.session.scalar(db.select(User).where(User.email == "bob@example.com"))
    user.role = "admin"
    db.session.commit()

    admin_res = client.get("/api/admin/ping")
    assert admin_res.status_code == 200
    assert admin_res.get_json()["admin"]["role"] == "admin"

    # Demote in DB: existing cookie must immediately be rejected with 403.
    user.role = "user"
    db.session.commit()
    assert client.get("/api/admin/ping").status_code == 403


def test_missing_csrf_token_rejected_on_post(client):
    """State-changing JWT requests without X-CSRF-TOKEN fail with 401."""
    client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Password123!"},
    )
    res = client.post("/api/auth/logout")
    assert res.status_code == 401


def test_rate_limit_on_register_and_login(client):
    """Repeated register and login requests trigger 429 rate limits."""
    # Register limit is 5 per minute
    for i in range(5):
        res = client.post(
            "/api/auth/register",
            json={
                "name": f"User {i}",
                "email": f"user{i}@example.com",
                "password": "Password123!",
            },
        )
        assert res.status_code == 201

    limited_reg = client.post(
        "/api/auth/register",
        json={"name": "User 5", "email": "user5@example.com", "password": "Password123!"},
    )
    assert limited_reg.status_code == 429

    # Login limit is 10 per minute
    for _ in range(10):
        res = client.post(
            "/api/auth/login",
            json={"email": "user0@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    limited_login = client.post(
        "/api/auth/login",
        json={"email": "user0@example.com", "password": "WrongPassword!"},
    )
    assert limited_login.status_code == 429


def test_cli_create_admin_new_and_existing_confirmation(app):
    """create-admin creates a new admin and confirms before promoting an existing user."""
    runner = app.test_cli_runner()

    # 1. Create brand-new admin
    res_new = runner.invoke(
        args=["create-admin"],
        input="RootAdmin@Example.com\nRoot Admin\nSuperSecret123!\nSuperSecret123!\n",
    )
    assert res_new.exit_code == 0
    assert "Created admin user 'rootadmin@example.com'." in res_new.output

    created = db.session.scalar(db.select(User).where(User.email == "rootadmin@example.com"))
    assert created is not None
    assert created.role == "admin"

    # 2. Existing user: decline confirmation -> stays 'user'
    regular = User(name="Regular", email="reg@example.com", password_hash="hashed", role="user")
    db.session.add(regular)
    db.session.commit()

    res_decline = runner.invoke(
        args=["create-admin"],
        input="reg@example.com\nn\n",
    )
    assert res_decline.exit_code == 0
    assert "Cancelled" in res_decline.output
    db.session.refresh(regular)
    assert regular.role == "user"

    # 3. Existing user: confirm promotion -> becomes 'admin'
    res_confirm = runner.invoke(
        args=["create-admin"],
        input="reg@example.com\ny\n",
    )
    assert res_confirm.exit_code == 0
    assert "Promoted 'reg@example.com' to admin." in res_confirm.output
    db.session.refresh(regular)
    assert regular.role == "admin"
