"""Product model."""

from __future__ import annotations

import sqlalchemy as sa

from app.extensions import db
from app.models.base import utcnow


class Product(db.Model):
    """Storefront product with integer paise pricing and non-negative stock."""

    __tablename__ = "products"
    __table_args__ = (
        db.CheckConstraint("price_paise > 0", name="ck_products_price_positive"),
        db.CheckConstraint("stock >= 0", name="ck_products_stock_non_negative"),
        db.Index("ix_products_active_category", "is_active", "category_id"),
        db.Index("ix_products_active_price", "is_active", "price_paise"),
        db.Index("ix_products_stock", "stock"),
    )

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(220), nullable=False, unique=True, index=True)
    description = db.Column(db.Text, nullable=False, default="", server_default="")
    sku = db.Column(db.String(64), nullable=False, unique=True, index=True)
    price_paise = db.Column(db.Integer, nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    image_url = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    category = db.relationship("Category", back_populates="products")
    order_items = db.relationship("OrderItem", back_populates="product", passive_deletes=True)

    def to_dict(self) -> dict:
        """Serialize product fields."""
        return {
            "id": self.id,
            "category_id": self.category_id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "sku": self.sku,
            "price_paise": self.price_paise,
            "stock": self.stock,
            "image_url": self.image_url,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
