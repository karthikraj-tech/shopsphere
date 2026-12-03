"""Authentication business logic."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import User
from app.utils.validators import normalize_email


class AuthConflictError(Exception):
    """Raised when attempting to register an already-used email."""


def register_customer(name: str, email: str, password: str) -> User:
    """Create a standard 'user' account with a Werkzeug-hashed password."""
    normalized_email = normalize_email(email)
    existing = db.session.scalar(db.select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AuthConflictError("Email is already registered.")

    # Public registration always assigns role='user' regardless of request payload.
    user = User(
        name=name,
        email=normalized_email,
        password_hash=generate_password_hash(password),
        role="user",
        is_active=True,
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AuthConflictError("Email is already registered.") from exc

    return user


def authenticate_user(email: str, password: str) -> User | None:
    """Verify normalized email and password, returning active User or None."""
    normalized_email = normalize_email(email)
    if not normalized_email or not password:
        return None

    user = db.session.scalar(db.select(User).where(User.email == normalized_email))
    if user is None or not user.is_active:
        return None
    if not check_password_hash(user.password_hash, password):
        return None
    return user
