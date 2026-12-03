"""User model."""

from __future__ import annotations

import sqlalchemy as sa

from app.extensions import db
from app.models.base import utcnow


class User(db.Model):
    """Registered customer or admin account."""

    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user", server_default="user")
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    addresses = db.relationship(
        "Address", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    cart = db.relationship(
        "Cart", back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )
    orders = db.relationship("Order", back_populates="user", passive_deletes=True)

    def to_dict(self) -> dict:
        """Serialize safe user fields without password_hash."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
