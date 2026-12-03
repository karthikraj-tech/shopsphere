"""Category model."""

from __future__ import annotations

import sqlalchemy as sa

from app.extensions import db
from app.models.base import utcnow


class Category(db.Model):
    """Product category; cannot be hard-deleted while products reference it."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(
        db.Boolean, nullable=False, default=True, server_default=sa.true(), index=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    products = db.relationship("Product", back_populates="category", passive_deletes=True)

    def to_dict(self) -> dict:
        """Serialize category fields."""
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
