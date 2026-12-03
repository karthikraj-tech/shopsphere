"""Order, order item, and order status history models."""

from __future__ import annotations

import sqlalchemy as sa

from app.extensions import db
from app.models.base import utcnow


class Order(db.Model):
    """Customer order with immutable pricing, address snapshot, and idempotency key."""

    __tablename__ = "orders"
    __table_args__ = (
        db.UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency"),
        db.CheckConstraint(
            "status IN ('pending_payment','placed','confirmed','packed','shipped','delivered','cancelled')",
            name="ck_orders_status",
        ),
        db.CheckConstraint(
            "payment_method IN ('cod','razorpay')",
            name="ck_orders_payment_method",
        ),
        db.CheckConstraint(
            "payment_status IN ('unpaid','paid','failed','refund_review')",
            name="ck_orders_payment_status",
        ),
        db.CheckConstraint("subtotal_paise >= 0", name="ck_orders_subtotal_non_negative"),
        db.CheckConstraint("shipping_paise >= 0", name="ck_orders_shipping_non_negative"),
        db.CheckConstraint("discount_paise >= 0", name="ck_orders_discount_non_negative"),
        db.CheckConstraint("total_paise >= 0", name="ck_orders_total_non_negative"),
        db.Index("ix_orders_user_created", "user_id", "created_at"),
        db.Index("ix_orders_status_created", "status", "created_at"),
        db.Index("ix_orders_status_expires", "status", "payment_expires_at"),
        db.Index("ix_orders_payment_status", "payment_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(32), nullable=False, unique=True, index=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="placed", server_default="placed")
    payment_method = db.Column(db.String(20), nullable=False)
    payment_status = db.Column(
        db.String(20), nullable=False, default="unpaid", server_default="unpaid"
    )

    # All amounts stored in integer paise
    subtotal_paise = db.Column(db.Integer, nullable=False)
    shipping_paise = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    discount_paise = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    total_paise = db.Column(db.Integer, nullable=False)

    # Shipping address snapshot captured at checkout
    shipping_full_name = db.Column(db.String(120), nullable=False)
    shipping_phone = db.Column(db.String(20), nullable=False)
    shipping_line1 = db.Column(db.String(255), nullable=False)
    shipping_line2 = db.Column(db.String(255), nullable=True)
    shipping_city = db.Column(db.String(100), nullable=False)
    shipping_state = db.Column(db.String(100), nullable=False)
    shipping_postal_code = db.Column(db.String(20), nullable=False)
    shipping_country = db.Column(
        db.String(60), nullable=False, default="India", server_default="India"
    )

    # Shipment tracking
    courier_name = db.Column(db.String(100), nullable=True)
    tracking_number = db.Column(db.String(100), nullable=True)

    # Stock restoration guard, idempotency verification & online payment fields (Phase 7A)
    payload_hash = db.Column(db.String(64), nullable=True)
    request_hash = db.Column(db.String(64), nullable=True)
    stock_restored = db.Column(db.Boolean, nullable=False, default=False, server_default=sa.false())
    payment_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    razorpay_order_id = db.Column(db.String(100), nullable=True, unique=True)
    razorpay_payment_id = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="orders")
    items = db.relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan", passive_deletes=True
    )
    status_history = db.relationship(
        "OrderStatusHistory",
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderStatusHistory.created_at",
    )


class OrderItem(db.Model):
    """Order line item with price/name snapshot; protects product from hard delete."""

    __tablename__ = "order_items"
    __table_args__ = (
        db.CheckConstraint("unit_price_paise > 0", name="ck_order_items_unit_price_positive"),
        db.CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        db.CheckConstraint("line_total_paise > 0", name="ck_order_items_line_total_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_name = db.Column(db.String(200), nullable=False)
    product_sku = db.Column(db.String(64), nullable=False)
    unit_price_paise = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    line_total_paise = db.Column(db.Integer, nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product", back_populates="order_items")


class OrderStatusHistory(db.Model):
    """Audit trail of every order status change."""

    __tablename__ = "order_status_history"
    __table_args__ = (
        db.Index("ix_order_status_history_order_created", "order_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    from_status = db.Column(db.String(30), nullable=True)
    to_status = db.Column(db.String(30), nullable=False)
    changed_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    order = db.relationship("Order", back_populates="status_history")
    changed_by = db.relationship("User")
