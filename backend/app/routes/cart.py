"""Shopping cart blueprint."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.services.cart_service import (
    CartError,
    add_item_to_cart,
    get_user_cart,
    merge_guest_cart,
    remove_item_from_cart,
    update_cart_item_quantity,
)
from app.utils.decorators import login_required
from app.utils.validators import validate_strict_int

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")


def _json_body() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


@cart_bp.get("")
@login_required
def get_cart():
    """Return the authenticated user's cart."""
    return jsonify({"cart": get_user_cart(g.current_user.id)}), 200


@cart_bp.post("/items")
@login_required
def add_cart_item():
    """Add an item to the authenticated user's cart."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    product_id, err = validate_strict_int(
        data.get("product_id"), field_name="product_id", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    quantity, err = validate_strict_int(
        data.get("quantity", 1), field_name="quantity", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    try:
        cart = add_item_to_cart(g.current_user.id, product_id, quantity)
    except CartError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"cart": cart}), 201


@cart_bp.patch("/items/<int:product_id>")
@login_required
def patch_cart_item(product_id: int):
    """Update cart item quantity (0 removes)."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    quantity, err = validate_strict_int(
        data.get("quantity"), field_name="quantity", min_value=0
    )
    if err:
        return jsonify({"error": err}), 400

    try:
        cart = update_cart_item_quantity(g.current_user.id, product_id, quantity)
    except CartError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"cart": cart}), 200


@cart_bp.delete("/items/<int:product_id>")
@login_required
def delete_cart_item(product_id: int):
    """Remove an item from the authenticated user's cart."""
    try:
        cart = remove_item_from_cart(g.current_user.id, product_id)
    except CartError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"cart": cart}), 200


@cart_bp.post("/merge")
@login_required
def merge_cart():
    """Idempotently merge guest cart items into the user's server cart."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_key = request.headers.get("Idempotency-Key") or data.get("merge_key")
    if not isinstance(raw_key, str) or not raw_key.strip() or len(raw_key.strip()) > 64:
        return (
            jsonify({"error": "A valid merge_key or Idempotency-Key (1-64 chars) is required."}),
            400,
        )
    merge_key = raw_key.strip()

    raw_items = data.get("items")
    if not isinstance(raw_items, list):
        return jsonify({"error": "items must be a list."}), 400

    validated_items: list[dict[str, int]] = []
    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            return jsonify({"error": f"items[{idx}] must be an object."}), 400
        pid, err = validate_strict_int(
            entry.get("product_id"), field_name=f"items[{idx}].product_id", min_value=1
        )
        if err:
            return jsonify({"error": err}), 400
        qty, err = validate_strict_int(
            entry.get("quantity"), field_name=f"items[{idx}].quantity", min_value=1
        )
        if err:
            return jsonify({"error": err}), 400
        validated_items.append({"product_id": pid, "quantity": qty})

    result = merge_guest_cart(
        user_id=g.current_user.id,
        merge_key=merge_key,
        guest_items=validated_items,
    )
    return jsonify(result), 200
