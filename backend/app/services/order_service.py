"""Transactional checkout, order tracking, cancellation, and admin status transitions."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any
from uuid import uuid4

import sqlalchemy as sa
from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.address import Address
from app.models.base import utcnow
from app.models.cart import Cart, CartItem
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.models.product import Product
from app.services.audit_service import record_audit_log
from app.services.cart_service import compute_shipping_paise

ALLOWED_ADMIN_TRANSITIONS: dict[str, set[str]] = {
    "pending_payment": {"cancelled"},
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"packed", "cancelled"},
    "packed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

USER_CANCELLABLE_STATUSES = {"placed", "confirmed"}


class OrderError(Exception):
    """Domain error with explicit HTTP status code and optional structured details."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def _hash_payload(address_id: int, payment_method: str) -> str:
    raw = json.dumps(
        {"address_id": address_id, "payment_method": payment_method},
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _hash_request(
    address_id: int, payment_method: str, items_pairs: list[tuple[int, int]]
) -> str:
    raw = json.dumps(
        {
            "address_id": address_id,
            "payment_method": payment_method,
            "items": sorted(items_pairs),
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _generate_order_number() -> str:
    return f"SS-{utcnow().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"


def serialize_order_summary(order: Order) -> dict[str, Any]:
    """Serialize top-level order fields including address snapshot and tracking."""
    return {
        "id": order.id,
        "order_number": order.order_number,
        "user_id": order.user_id,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "subtotal_paise": order.subtotal_paise,
        "shipping_paise": order.shipping_paise,
        "discount_paise": order.discount_paise,
        "total_paise": order.total_paise,
        "shipping_address": {
            "full_name": order.shipping_full_name,
            "phone": order.shipping_phone,
            "line1": order.shipping_line1,
            "line2": order.shipping_line2,
            "city": order.shipping_city,
            "state": order.shipping_state,
            "postal_code": order.shipping_postal_code,
            "country": order.shipping_country,
        },
        "courier_name": order.courier_name,
        "tracking_number": order.tracking_number,
        "stock_restored": order.stock_restored,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


def serialize_order_detail(order: Order) -> dict[str, Any]:
    """Serialize order along with item snapshots and status timeline."""
    items = [
        {
            "id": item.id,
            "product_id": item.product_id,
            "product_name": item.product_name,
            "product_sku": item.product_sku,
            "unit_price_paise": item.unit_price_paise,
            "quantity": item.quantity,
            "line_total_paise": item.line_total_paise,
        }
        for item in sorted(order.items, key=lambda i: i.id)
    ]
    history = [
        {
            "id": h.id,
            "from_status": h.from_status,
            "to_status": h.to_status,
            "changed_by_user_id": h.changed_by_user_id,
            "note": h.note,
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in sorted(order.status_history, key=lambda h: (h.created_at, h.id))
    ]
    return {
        "order": serialize_order_summary(order),
        "items": items,
        "history": history,
    }


def _load_order_with_relations(order_id: int) -> Order:
    order = db.session.scalar(
        db.select(Order)
        .options(
            joinedload(Order.items),
            joinedload(Order.status_history),
        )
        .where(Order.id == order_id)
    )
    assert order is not None
    return order


def _check_existing_idempotent_order(
    *,
    user_id: int,
    idempotency_key: str,
    payload_hash: str,
    current_cart_items: list[CartItem] | None = None,
    address_id: int,
    payment_method: str,
) -> dict[str, Any] | None:
    existing = db.session.scalar(
        db.select(Order)
        .options(joinedload(Order.items), joinedload(Order.status_history))
        .where(Order.user_id == user_id, Order.idempotency_key == idempotency_key)
    )
    if existing is None:
        return None

    if existing.payload_hash != payload_hash:
        raise OrderError(
            "Idempotency-Key was already used with different checkout data.", 409
        )

    if current_cart_items:
        req_hash = _hash_request(
            address_id,
            payment_method,
            [(item.product_id, item.quantity) for item in current_cart_items],
        )
        if existing.request_hash != req_hash:
            raise OrderError(
                "Idempotency-Key was already used with different cart items.", 409
            )

    return serialize_order_detail(existing)


def checkout_cod(
    *,
    user_id: int,
    address_id: int,
    payment_method: str,
    idempotency_key: str,
    expected_total_paise: int | None = None,
    expected_subtotal_paise: int | None = None,
    expected_item_prices: dict[int, int] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Place a COD order in one atomic transaction with idempotency and stock safety.

    Returns (serialized_order_detail, created_new).
    """
    if payment_method != "cod":
        raise OrderError("Only 'cod' payment_method is supported right now.", 400)

    payload_hash = _hash_payload(address_id, payment_method)

    # Load user's server cart items up front to detect replay vs reused key with new cart items.
    cart = db.session.scalar(db.select(Cart).where(Cart.user_id == user_id))
    cart_items = (
        db.session.scalars(
            db.select(CartItem)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.product_id.asc())
        ).all()
        if cart is not None
        else []
    )

    existing_detail = _check_existing_idempotent_order(
        user_id=user_id,
        idempotency_key=idempotency_key,
        payload_hash=payload_hash,
        current_cart_items=cart_items,
        address_id=address_id,
        payment_method=payment_method,
    )
    if existing_detail is not None:
        return existing_detail, False

    address = db.session.scalar(
        db.select(Address).where(
            Address.id == address_id, Address.user_id == user_id
        )
    )
    if address is None:
        raise OrderError("Shipping address not found.", 404)

    if cart is None or not cart_items:
        raise OrderError("Your cart is empty.", 400)

    req_hash = _hash_request(
        address_id,
        payment_method,
        [(item.product_id, item.quantity) for item in cart_items],
    )

    # Process products in sorted product_id order inside one transaction.
    snapshots: list[dict[str, Any]] = []
    for cart_item in cart_items:
        product = db.session.scalar(
            db.select(Product)
            .options(joinedload(Product.category))
            .where(Product.id == cart_item.product_id)
        )
        cat_active = bool(product and product.category and product.category.is_active)
        if product is None or not product.is_active or not cat_active:
            db.session.rollback()
            raise OrderError(
                "One or more items in your cart are no longer available.",
                409,
                details={
                    "item": {
                        "product_id": cart_item.product_id,
                        "name": product.name if product else None,
                        "requested_quantity": cart_item.quantity,
                        "available_stock": product.stock if product else 0,
                        "is_active": False,
                    }
                },
            )

        if (
            expected_item_prices is not None
            and product.id in expected_item_prices
            and expected_item_prices[product.id] != product.price_paise
        ):
            db.session.rollback()
            raise OrderError(
                "A product price changed since you reviewed your order. Please review your cart again.",
                409,
                details={
                    "item": {
                        "product_id": product.id,
                        "name": product.name,
                        "expected_price_paise": expected_item_prices[product.id],
                        "current_price_paise": product.price_paise,
                    }
                },
            )

        # Atomic conditional stock decrement (never below zero; active products only).
        update_res = db.session.execute(
            sa.update(Product)
            .where(
                Product.id == product.id,
                Product.is_active.is_(True),
                Product.stock >= cart_item.quantity,
            )
            .values(stock=Product.stock - cart_item.quantity, updated_at=utcnow())
        )
        if update_res.rowcount == 0:
            db.session.rollback()
            # If a concurrent identical request just committed and took the last unit,
            # return the original order instead of failing with out-of-stock.
            concurrent_order = _check_existing_idempotent_order(
                user_id=user_id,
                idempotency_key=idempotency_key,
                payload_hash=payload_hash,
                current_cart_items=None,
                address_id=address_id,
                payment_method=payment_method,
            )
            if concurrent_order is not None:
                return concurrent_order, False

            fresh_product = db.session.get(Product, product.id)
            raise OrderError(
                f"Insufficient stock for {product.name}.",
                409,
                details={
                    "item": {
                        "product_id": product.id,
                        "name": product.name,
                        "requested_quantity": cart_item.quantity,
                        "available_stock": fresh_product.stock if fresh_product else 0,
                        "is_active": bool(fresh_product and fresh_product.is_active),
                    }
                },
            )

        line_total = product.price_paise * cart_item.quantity
        snapshots.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "product_sku": product.sku,
                "unit_price_paise": product.price_paise,
                "quantity": cart_item.quantity,
                "line_total_paise": line_total,
            }
        )

    subtotal_paise = sum(item["line_total_paise"] for item in snapshots)
    shipping_paise = compute_shipping_paise(subtotal_paise)
    discount_paise = 0
    total_paise = subtotal_paise + shipping_paise - discount_paise

    if expected_subtotal_paise is not None and expected_subtotal_paise != subtotal_paise:
        db.session.rollback()
        raise OrderError(
            "Order subtotal changed since you reviewed your order. Please review your cart again.",
            409,
            details={
                "expected_subtotal_paise": expected_subtotal_paise,
                "current_subtotal_paise": subtotal_paise,
                "current_total_paise": total_paise,
            },
        )

    if expected_total_paise is not None and expected_total_paise != total_paise:
        db.session.rollback()
        raise OrderError(
            "Order total changed since you reviewed your order. Please review your cart again.",
            409,
            details={
                "expected_total_paise": expected_total_paise,
                "current_total_paise": total_paise,
            },
        )

    order = Order(
        order_number=_generate_order_number(),
        user_id=user_id,
        idempotency_key=idempotency_key,
        payload_hash=payload_hash,
        request_hash=req_hash,
        status="placed",
        payment_method=payment_method,
        payment_status="unpaid",
        subtotal_paise=subtotal_paise,
        shipping_paise=shipping_paise,
        discount_paise=discount_paise,
        total_paise=total_paise,
        shipping_full_name=address.full_name,
        shipping_phone=address.phone,
        shipping_line1=address.line1,
        shipping_line2=address.line2,
        shipping_city=address.city,
        shipping_state=address.state,
        shipping_postal_code=address.postal_code,
        shipping_country=address.country,
        stock_restored=False,
    )
    db.session.add(order)

    try:
        db.session.flush()
        for snap in snapshots:
            db.session.add(OrderItem(order_id=order.id, **snap))

        db.session.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status="placed",
                changed_by_user_id=user_id,
                note="Order placed (Cash on Delivery)",
            )
        )
        db.session.execute(sa.delete(CartItem).where(CartItem.cart_id == cart.id))
        cart.updated_at = utcnow()
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        existing = db.session.scalar(
            db.select(Order)
            .options(joinedload(Order.items), joinedload(Order.status_history))
            .where(Order.user_id == user_id, Order.idempotency_key == idempotency_key)
        )
        if existing is not None:
            if existing.payload_hash != payload_hash or existing.request_hash != req_hash:
                raise OrderError(
                    "Idempotency-Key was already used with different checkout data.", 409
                ) from exc
            return serialize_order_detail(existing), False
        raise OrderError("Could not place order due to a conflict.", 409) from exc

    loaded = _load_order_with_relations(order.id)
    return serialize_order_detail(loaded), True


def list_orders_paginated(
    *,
    user_id: int | None = None,
    status: str | None = None,
    payment_status: str | None = None,
    q: str | None = None,
    page: int = 1,
    per_page: int | None = None,
) -> dict[str, Any]:
    """List orders for either a specific customer or an admin with optional filters."""
    default_size = current_app.config.get("DEFAULT_PAGE_SIZE", 12)
    max_size = current_app.config.get("MAX_PAGE_SIZE", 50)
    resolved_per_page = min(per_page if per_page is not None else default_size, max_size)

    query = db.select(Order)
    if user_id is not None:
        query = query.where(Order.user_id == user_id)
    if status:
        query = query.where(Order.status == status.strip().lower())
    if payment_status:
        query = query.where(Order.payment_status == payment_status.strip().lower())
    if q:
        cleaned = q.strip()
        if cleaned:
            escaped = cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            query = query.where(
                sa.or_(
                    Order.order_number.ilike(pattern, escape="\\"),
                    Order.shipping_full_name.ilike(pattern, escape="\\"),
                    Order.shipping_phone.ilike(pattern, escape="\\"),
                )
            )

    total = int(
        db.session.scalar(sa.select(sa.func.count()).select_from(query.subquery())) or 0
    )
    total_pages = max(1, math.ceil(total / resolved_per_page)) if total > 0 else 0

    orders = db.session.scalars(
        query.order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * resolved_per_page)
        .limit(resolved_per_page)
    ).all()

    return {
        "items": [serialize_order_summary(order) for order in orders],
        "page": page,
        "per_page": resolved_per_page,
        "total": total,
        "total_pages": total_pages,
    }


def get_order_detail(
    *, order_number: str, user_id: int | None = None
) -> dict[str, Any]:
    """Fetch order detail; when user_id is provided, another user's order returns 404."""
    query = (
        db.select(Order)
        .options(joinedload(Order.items), joinedload(Order.status_history))
        .where(Order.order_number == order_number.strip())
    )
    if user_id is not None:
        query = query.where(Order.user_id == user_id)

    order = db.session.scalar(query)
    if order is None:
        raise OrderError("Order not found.", 404)
    return serialize_order_detail(order)


def _restore_order_stock(order_items: list[OrderItem]) -> None:
    """Restore product stock in product_id order inside the active transaction."""
    for item in sorted(order_items, key=lambda i: i.product_id):
        db.session.execute(
            sa.update(Product)
            .where(Product.id == item.product_id)
            .values(stock=Product.stock + item.quantity, updated_at=utcnow())
        )


def cancel_order_by_user(
    *, order_number: str, user_id: int, note: str | None = None
) -> dict[str, Any]:
    """Allow owner to cancel while placed or confirmed, restoring stock exactly once."""
    order = db.session.scalar(
        db.select(Order)
        .options(joinedload(Order.items))
        .where(Order.order_number == order_number.strip(), Order.user_id == user_id)
    )
    if order is None:
        raise OrderError("Order not found.", 404)

    if order.status not in USER_CANCELLABLE_STATUSES:
        raise OrderError(
            f"Orders in '{order.status}' status cannot be cancelled.", 409
        )

    from_status = order.status
    new_payment_status = (
        "refund_review" if order.payment_status == "paid" else order.payment_status
    )

    update_res = db.session.execute(
        sa.update(Order)
        .where(
            Order.id == order.id,
            Order.status == from_status,
            Order.stock_restored.is_(False),
        )
        .values(
            status="cancelled",
            payment_status=new_payment_status,
            stock_restored=True,
            updated_at=utcnow(),
        )
    )
    if update_res.rowcount == 0:
        db.session.rollback()
        raise OrderError("Order has already been updated or cancelled.", 409)

    _restore_order_stock(order.items)
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=from_status,
            to_status="cancelled",
            changed_by_user_id=user_id,
            note=note or "Cancelled by customer",
        )
    )
    record_audit_log(
        actor_user_id=user_id,
        action="order.cancel",
        entity_type="order",
        entity_id=order.id,
        details={"order_number": order.order_number, "from_status": from_status},
    )
    db.session.commit()
    db.session.expire_all()
    return serialize_order_detail(_load_order_with_relations(order.id))


def admin_update_order_status(
    *,
    order_number: str,
    to_status: str,
    admin_user_id: int,
    note: str | None = None,
    courier_name: str | None = None,
    tracking_number: str | None = None,
) -> dict[str, Any]:
    """Transition an order along allowed admin paths using a conditional atomic update."""
    order = db.session.scalar(
        db.select(Order)
        .options(joinedload(Order.items))
        .where(Order.order_number == order_number.strip())
    )
    if order is None:
        raise OrderError("Order not found.", 404)

    from_status = order.status
    allowed_next = ALLOWED_ADMIN_TRANSITIONS.get(from_status, set())
    if to_status not in allowed_next:
        raise OrderError(
            f"Cannot transition order from '{from_status}' to '{to_status}'.", 409
        )

    if to_status == "shipped":
        if not courier_name or not tracking_number:
            raise OrderError(
                "Both courier and tracking_number are required when marking an order shipped.",
                400,
            )

    new_payment_status = order.payment_status
    new_stock_restored = order.stock_restored
    if to_status == "delivered" and order.payment_method == "cod" and order.payment_status == "unpaid":
        new_payment_status = "paid"
    elif to_status == "cancelled":
        new_stock_restored = True
        if order.payment_status == "paid":
            new_payment_status = "refund_review"

    values: dict[str, Any] = {
        "status": to_status,
        "payment_status": new_payment_status,
        "stock_restored": new_stock_restored,
        "updated_at": utcnow(),
    }
    if to_status == "shipped":
        values["courier_name"] = courier_name
        values["tracking_number"] = tracking_number

    where_clauses = [Order.id == order.id, Order.status == from_status]
    if to_status == "cancelled":
        where_clauses.append(Order.stock_restored.is_(False))

    update_res = db.session.execute(
        sa.update(Order).where(*where_clauses).values(**values)
    )
    if update_res.rowcount == 0:
        db.session.rollback()
        raise OrderError(
            "Order status changed concurrently. Please refresh and try again.", 409
        )

    if to_status == "cancelled":
        _restore_order_stock(order.items)

    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=from_status,
            to_status=to_status,
            changed_by_user_id=admin_user_id,
            note=note or f"Status updated to {to_status}",
        )
    )
    record_audit_log(
        actor_user_id=admin_user_id,
        action="order.status_update",
        entity_type="order",
        entity_id=order.id,
        details={
            "order_number": order.order_number,
            "from_status": from_status,
            "to_status": to_status,
            "payment_status": new_payment_status,
            "courier_name": courier_name if to_status == "shipped" else None,
            "tracking_number": tracking_number if to_status == "shipped" else None,
            "note": note,
        },
    )
    db.session.commit()
    db.session.expire_all()
    return serialize_order_detail(_load_order_with_relations(order.id))
