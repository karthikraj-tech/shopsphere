"""Customer checkout and order tracking blueprint."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.services.order_service import (
    OrderError,
    cancel_order_by_user,
    checkout_cod,
    get_order_detail,
    list_orders_paginated,
)
from app.utils.decorators import login_required
from app.utils.validators import parse_query_int, validate_strict_int

orders_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


def _json_body() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _parse_expected_item_prices(raw: object) -> tuple[dict[int, int] | None, str | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, dict):
        return None, "expected_item_prices must be an object mapping product_id to paise."
    parsed: dict[int, int] = {}
    for raw_pid, raw_price in raw.items():
        try:
            pid = int(raw_pid)
        except (TypeError, ValueError):
            return None, "expected_item_prices keys must be product IDs."
        if pid < 1:
            return None, "expected_item_prices keys must be positive integers."
        price, err = validate_strict_int(
            raw_price, field_name=f"expected_item_prices[{raw_pid}]", min_value=1
        )
        if err:
            return None, err
        parsed[pid] = price
    return parsed, None


@orders_bp.post("/checkout")
@login_required
def checkout():
    """Place a COD order from the user's server cart in one atomic transaction."""
    raw_key = request.headers.get("Idempotency-Key")
    if not isinstance(raw_key, str) or not raw_key.strip() or len(raw_key.strip()) > 64:
        return (
            jsonify({"error": "Idempotency-Key header (1-64 characters) is required."}),
            400,
        )
    idempotency_key = raw_key.strip()

    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    address_id, err = validate_strict_int(
        data.get("address_id"), field_name="address_id", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    payment_method = data.get("payment_method")
    if not isinstance(payment_method, str) or not payment_method.strip():
        return jsonify({"error": "payment_method is required."}), 400
    payment_method = payment_method.strip().lower()

    expected_total = None
    if "expected_total_paise" in data and data["expected_total_paise"] is not None:
        expected_total, err = validate_strict_int(
            data["expected_total_paise"], field_name="expected_total_paise", min_value=0
        )
        if err:
            return jsonify({"error": err}), 400

    expected_subtotal = None
    if "expected_subtotal_paise" in data and data["expected_subtotal_paise"] is not None:
        expected_subtotal, err = validate_strict_int(
            data["expected_subtotal_paise"],
            field_name="expected_subtotal_paise",
            min_value=0,
        )
        if err:
            return jsonify({"error": err}), 400

    expected_item_prices, err = _parse_expected_item_prices(
        data.get("expected_item_prices")
    )
    if err:
        return jsonify({"error": err}), 400

    try:
        result, created_new = checkout_cod(
            user_id=g.current_user.id,
            address_id=address_id,
            payment_method=payment_method,
            idempotency_key=idempotency_key,
            expected_total_paise=expected_total,
            expected_subtotal_paise=expected_subtotal,
            expected_item_prices=expected_item_prices,
        )
    except OrderError as exc:
        return jsonify({"error": exc.message, **exc.details}), exc.status_code

    return jsonify(result), (201 if created_new else 200)


@orders_bp.get("")
@login_required
def list_my_orders():
    """List paginated orders belonging to the authenticated user."""
    page, err = parse_query_int(
        request.args.get("page"), field_name="page", default=1, min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    per_page, err = parse_query_int(
        request.args.get("per_page"), field_name="per_page", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    result = list_orders_paginated(
        user_id=g.current_user.id,
        status=request.args.get("status"),
        page=page,
        per_page=per_page,
    )
    return jsonify(result), 200


@orders_bp.get("/<string:order_number>")
@login_required
def get_my_order(order_number: str):
    """Return order detail and status timeline for the order owner."""
    try:
        result = get_order_detail(
            order_number=order_number, user_id=g.current_user.id
        )
    except OrderError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200


@orders_bp.post("/<string:order_number>/cancel")
@login_required
def cancel_my_order(order_number: str):
    """Cancel an owned order (while placed or confirmed) and restore stock once."""
    data = request.get_json(silent=True)
    note = None
    if isinstance(data, dict) and data.get("note") is not None:
        if not isinstance(data["note"], str) or len(data["note"].strip()) > 500:
            return jsonify({"error": "note must be a string up to 500 characters."}), 400
        note = data["note"].strip() or None

    try:
        result = cancel_order_by_user(
            order_number=order_number,
            user_id=g.current_user.id,
            note=note,
        )
    except OrderError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200
