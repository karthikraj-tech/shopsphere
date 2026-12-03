"""Persistent shopping cart and idempotent guest-cart merge services."""

from __future__ import annotations

from typing import Any

from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.base import utcnow
from app.models.cart import Cart, CartItem
from app.models.product import Product


class CartError(Exception):
    """Domain error for cart operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def compute_shipping_paise(subtotal_paise: int) -> int:
    """Compute server-side shipping fee in paise from config."""
    if subtotal_paise <= 0:
        return 0
    threshold = current_app.config["FREE_SHIPPING_THRESHOLD_PAISE"]
    fee = current_app.config["SHIPPING_FEE_PAISE"]
    return 0 if subtotal_paise >= threshold else fee


def _get_or_create_cart(user_id: int, *, lock_for_update: bool = False) -> Cart:
    stmt = db.select(Cart).where(Cart.user_id == user_id)
    if lock_for_update:
        stmt = stmt.with_for_update()
    cart = db.session.scalar(stmt)
    if cart is not None:
        return cart

    cart = Cart(user_id=user_id)
    db.session.add(cart)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        stmt = db.select(Cart).where(Cart.user_id == user_id)
        if lock_for_update:
            stmt = stmt.with_for_update()
        cart = db.session.scalar(stmt)
        assert cart is not None
    return cart


def serialize_cart(cart: Cart | None) -> dict[str, Any]:
    """Serialize cart items and server-calculated totals in integer paise."""
    max_qty = current_app.config["MAX_CART_ITEM_QTY"]
    threshold = current_app.config["FREE_SHIPPING_THRESHOLD_PAISE"]

    if cart is None:
        return {
            "items": [],
            "subtotal_paise": 0,
            "shipping_paise": 0,
            "free_shipping_threshold_paise": threshold,
            "estimated_total_paise": 0,
            "item_count": 0,
            "max_item_qty": max_qty,
        }

    cart_items = db.session.scalars(
        db.select(CartItem)
        .options(joinedload(CartItem.product).joinedload(Product.category))
        .where(CartItem.cart_id == cart.id)
        .order_by(CartItem.id.asc())
    ).all()

    serialized_items: list[dict[str, Any]] = []
    subtotal_paise = 0
    item_count = 0

    for item in cart_items:
        product = item.product
        cat_active = bool(product.category and product.category.is_active)
        active = bool(product.is_active and cat_active)
        line_total = product.price_paise * item.quantity
        subtotal_paise += line_total
        item_count += item.quantity

        stock_issue = None
        if not active:
            stock_issue = "Product is no longer available."
        elif item.quantity > product.stock:
            stock_issue = f"Only {product.stock} left in stock."

        serialized_items.append(
            {
                "id": item.id,
                "product_id": product.id,
                "quantity": item.quantity,
                "unit_price_paise": product.price_paise,
                "line_total_paise": line_total,
                "available": active and item.quantity <= product.stock,
                "stock_issue": stock_issue,
                "product": {
                    "id": product.id,
                    "name": product.name,
                    "slug": product.slug,
                    "sku": product.sku,
                    "price_paise": product.price_paise,
                    "stock": product.stock,
                    "image_url": product.image_url,
                    "is_active": active,
                },
            }
        )

    shipping_paise = compute_shipping_paise(subtotal_paise)
    return {
        "items": serialized_items,
        "subtotal_paise": subtotal_paise,
        "shipping_paise": shipping_paise,
        "free_shipping_threshold_paise": threshold,
        "estimated_total_paise": subtotal_paise + shipping_paise,
        "item_count": item_count,
        "max_item_qty": max_qty,
    }


def get_user_cart(user_id: int) -> dict[str, Any]:
    """Return the user's current cart without creating empty rows unnecessarily."""
    cart = db.session.scalar(db.select(Cart).where(Cart.user_id == user_id))
    return serialize_cart(cart)


def _get_active_product(product_id: int) -> Product:
    product = db.session.scalar(
        db.select(Product)
        .options(joinedload(Product.category))
        .where(Product.id == product_id)
    )
    if product is None or not product.is_active or not product.category or not product.category.is_active:
        raise CartError("Product not found or unavailable.", 404)
    return product


def add_item_to_cart(user_id: int, product_id: int, quantity: int) -> dict[str, Any]:
    """Add quantity of an active product to the user's cart."""
    max_qty = current_app.config["MAX_CART_ITEM_QTY"]
    if quantity < 1 or quantity > max_qty:
        raise CartError(f"Quantity must be between 1 and {max_qty}.", 400)

    product = _get_active_product(product_id)
    cart = _get_or_create_cart(user_id, lock_for_update=True)

    item = db.session.scalar(
        db.select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.product_id == product_id
        )
    )
    new_qty = (item.quantity if item else 0) + quantity

    if new_qty > max_qty:
        raise CartError(f"Maximum {max_qty} units allowed per item.", 400)
    if new_qty > product.stock:
        raise CartError(
            f"Only {product.stock} unit(s) available for {product.name}.", 409
        )

    if item is None:
        item = CartItem(cart_id=cart.id, product_id=product_id, quantity=new_qty)
        db.session.add(item)
    else:
        item.quantity = new_qty

    cart.updated_at = utcnow()
    db.session.commit()
    return serialize_cart(cart)


def update_cart_item_quantity(
    user_id: int, product_id: int, quantity: int
) -> dict[str, Any]:
    """Set exact quantity for an item in the cart (0 removes the item)."""
    max_qty = current_app.config["MAX_CART_ITEM_QTY"]
    if quantity < 0 or quantity > max_qty:
        raise CartError(f"Quantity must be between 0 and {max_qty}.", 400)

    cart = db.session.scalar(db.select(Cart).where(Cart.user_id == user_id))
    if cart is None:
        raise CartError("Cart item not found.", 404)

    item = db.session.scalar(
        db.select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.product_id == product_id
        )
    )
    if item is None:
        raise CartError("Cart item not found.", 404)

    if quantity == 0:
        db.session.delete(item)
        cart.updated_at = utcnow()
        db.session.commit()
        return serialize_cart(cart)

    product = _get_active_product(product_id)
    if quantity > product.stock:
        raise CartError(
            f"Only {product.stock} unit(s) available for {product.name}.", 409
        )

    item.quantity = quantity
    cart.updated_at = utcnow()
    db.session.commit()
    return serialize_cart(cart)


def remove_item_from_cart(user_id: int, product_id: int) -> dict[str, Any]:
    """Remove an item from the user's cart."""
    cart = db.session.scalar(db.select(Cart).where(Cart.user_id == user_id))
    if cart is None:
        raise CartError("Cart item not found.", 404)

    item = db.session.scalar(
        db.select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.product_id == product_id
        )
    )
    if item is None:
        raise CartError("Cart item not found.", 404)

    db.session.delete(item)
    cart.updated_at = utcnow()
    db.session.commit()
    return serialize_cart(cart)


def merge_guest_cart(
    *,
    user_id: int,
    merge_key: str,
    guest_items: list[dict[str, int]],
) -> dict[str, Any]:
    """Idempotently sum guest cart items into server cart, capped at stock & per-item limit."""
    max_qty = current_app.config["MAX_CART_ITEM_QTY"]
    cart = _get_or_create_cart(user_id, lock_for_update=True)

    if cart.last_merge_key == merge_key:
        return {
            "cart": serialize_cart(cart),
            "warnings": [],
            "merged": False,
        }

    # Collapse duplicate product_ids in the guest payload first.
    aggregated: dict[int, int] = {}
    for entry in guest_items:
        pid = entry["product_id"]
        aggregated[pid] = aggregated.get(pid, 0) + entry["quantity"]

    warnings: list[str] = []
    for product_id in sorted(aggregated.keys()):
        guest_qty = aggregated[product_id]
        product = db.session.scalar(
            db.select(Product)
            .options(joinedload(Product.category))
            .where(Product.id == product_id)
        )
        if (
            product is None
            or not product.is_active
            or not product.category
            or not product.category.is_active
        ):
            warnings.append(f"Product #{product_id} is unavailable and was skipped.")
            continue

        existing = db.session.scalar(
            db.select(CartItem).where(
                CartItem.cart_id == cart.id, CartItem.product_id == product_id
            )
        )
        existing_qty = existing.quantity if existing else 0
        combined_qty = existing_qty + guest_qty
        capped_qty = min(combined_qty, product.stock, max_qty)

        if capped_qty <= 0:
            if existing is not None:
                db.session.delete(existing)
            warnings.append(f"{product.name} is out of stock and was skipped.")
            continue

        if capped_qty < combined_qty:
            warnings.append(
                f"{product.name} quantity was capped at {capped_qty} due to stock or item limits."
            )

        if existing is None:
            db.session.add(
                CartItem(cart_id=cart.id, product_id=product_id, quantity=capped_qty)
            )
        else:
            existing.quantity = capped_qty

    cart.last_merge_key = merge_key
    cart.updated_at = utcnow()
    db.session.commit()

    return {
        "cart": serialize_cart(cart),
        "warnings": warnings,
        "merged": True,
    }
