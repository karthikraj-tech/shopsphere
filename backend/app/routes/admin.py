"""Admin blueprint: category, product, stock, low-stock, and audit log APIs."""

from __future__ import annotations

import math

import sqlalchemy as sa
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.product import Product
from app.services.audit_service import serialize_audit_log
from app.services.catalog_service import (
    CatalogError,
    adjust_product_stock,
    create_category,
    create_product,
    list_products_paginated,
    serialize_product,
    update_category,
    update_product,
)
from app.services.order_service import (
    OrderError,
    admin_update_order_status,
    get_order_detail,
    list_orders_paginated,
)
from app.utils.decorators import admin_required
from app.utils.validators import (
    parse_query_bool,
    parse_query_int,
    validate_image_url,
    validate_name,
    validate_slug,
    validate_strict_int,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _json_body() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


@admin_bp.get("/ping")
@admin_required
def admin_ping():
    """Verify server-side admin role enforcement."""
    return jsonify({"status": "ok", "admin": g.current_user.to_dict()}), 200


@admin_bp.get("/categories")
@admin_required
def admin_list_categories():
    """Return all categories (active and inactive) for administrators."""
    categories = db.session.scalars(
        db.select(Category).order_by(Category.name.asc())
    ).all()
    return jsonify({"categories": [cat.to_dict() for cat in categories]}), 200


@admin_bp.post("/categories")
@admin_required
def admin_create_category():
    """Create a new product category."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    name, err = validate_name(
        data.get("name"), field_name="Category name", min_len=2, max_len=100
    )
    if err:
        return jsonify({"error": err}), 400

    description = data.get("description")
    if description is not None and not isinstance(description, str):
        return jsonify({"error": "Description must be a string."}), 400

    is_active = data.get("is_active", True)
    if not isinstance(is_active, bool):
        return jsonify({"error": "is_active must be a boolean."}), 400

    try:
        category = create_category(
            name=name,
            raw_slug=data.get("slug"),
            description=description.strip() if isinstance(description, str) else None,
            is_active=is_active,
            actor_user_id=g.current_user.id,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"category": category.to_dict()}), 201


@admin_bp.patch("/categories/<int:category_id>")
@admin_required
def admin_update_category(category_id: int):
    """Edit, deactivate, or reactivate an existing category."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    updates: dict = {}
    if "name" in data:
        name, err = validate_name(
            data["name"], field_name="Category name", min_len=2, max_len=100
        )
        if err:
            return jsonify({"error": err}), 400
        updates["name"] = name

    if "slug" in data:
        slug, err = validate_slug(data["slug"], max_len=120)
        if err:
            return jsonify({"error": err}), 400
        updates["slug"] = slug

    if "description" in data:
        desc = data["description"]
        if desc is not None and not isinstance(desc, str):
            return jsonify({"error": "Description must be a string."}), 400
        updates["description"] = desc.strip() if isinstance(desc, str) else None

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active must be a boolean."}), 400
        updates["is_active"] = data["is_active"]

    try:
        category = update_category(
            category_id=category_id,
            updates=updates,
            actor_user_id=g.current_user.id,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"category": category.to_dict()}), 200


@admin_bp.get("/products")
@admin_required
def admin_list_products():
    """List all products (including inactive) with filtering and pagination."""
    is_active, err = parse_query_bool(
        request.args.get("is_active"), field_name="is_active"
    )
    if err:
        return jsonify({"error": err}), 400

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

    sort_key = request.args.get("sort", "newest").strip()

    try:
        result = list_products_paginated(
            public_only=False,
            q=request.args.get("q"),
            category_slug=request.args.get("category"),
            is_active=is_active,
            sort_key=sort_key,
            page=page,
            per_page=per_page,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200


@admin_bp.post("/products")
@admin_required
def admin_create_product():
    """Create a new product with validated paise pricing and image URL."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    category_id, err = validate_strict_int(
        data.get("category_id"), field_name="category_id", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    name, err = validate_name(
        data.get("name"), field_name="Product name", min_len=2, max_len=200
    )
    if err:
        return jsonify({"error": err}), 400

    sku, err = validate_name(data.get("sku"), field_name="SKU", min_len=2, max_len=64)
    if err:
        return jsonify({"error": err}), 400

    price_paise, err = validate_strict_int(
        data.get("price_paise"), field_name="price_paise", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    raw_stock = data.get("stock", 0)
    stock, err = validate_strict_int(raw_stock, field_name="stock", min_value=0)
    if err:
        return jsonify({"error": err}), 400

    description = data.get("description", "")
    if not isinstance(description, str):
        return jsonify({"error": "Description must be a string."}), 400

    image_url, err = validate_image_url(data.get("image_url"))
    if err:
        return jsonify({"error": err}), 400

    is_active = data.get("is_active", True)
    if not isinstance(is_active, bool):
        return jsonify({"error": "is_active must be a boolean."}), 400

    try:
        product = create_product(
            category_id=category_id,
            name=name,
            raw_slug=data.get("slug"),
            description=description.strip(),
            sku=sku.upper(),
            price_paise=price_paise,
            stock=stock,
            image_url=image_url,
            is_active=is_active,
            actor_user_id=g.current_user.id,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"product": serialize_product(product)}), 201


@admin_bp.patch("/products/<int:product_id>")
@admin_required
def admin_update_product(product_id: int):
    """Edit, deactivate, or reactivate a product without overwriting stock."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    if "stock" in data:
        return (
            jsonify(
                {
                    "error": "Stock cannot be edited directly. Use POST /api/admin/products/<id>/stock."
                }
            ),
            400,
        )

    updates: dict = {}
    if "category_id" in data:
        category_id, err = validate_strict_int(
            data["category_id"], field_name="category_id", min_value=1
        )
        if err:
            return jsonify({"error": err}), 400
        updates["category_id"] = category_id

    if "name" in data:
        name, err = validate_name(
            data["name"], field_name="Product name", min_len=2, max_len=200
        )
        if err:
            return jsonify({"error": err}), 400
        updates["name"] = name

    if "slug" in data:
        slug, err = validate_slug(data["slug"], max_len=220)
        if err:
            return jsonify({"error": err}), 400
        updates["slug"] = slug

    if "sku" in data:
        sku, err = validate_name(data["sku"], field_name="SKU", min_len=2, max_len=64)
        if err:
            return jsonify({"error": err}), 400
        updates["sku"] = sku.upper()

    if "price_paise" in data:
        price_paise, err = validate_strict_int(
            data["price_paise"], field_name="price_paise", min_value=1
        )
        if err:
            return jsonify({"error": err}), 400
        updates["price_paise"] = price_paise

    if "description" in data:
        if not isinstance(data["description"], str):
            return jsonify({"error": "Description must be a string."}), 400
        updates["description"] = data["description"].strip()

    if "image_url" in data:
        image_url, err = validate_image_url(data["image_url"])
        if err:
            return jsonify({"error": err}), 400
        updates["image_url"] = image_url

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active must be a boolean."}), 400
        updates["is_active"] = data["is_active"]

    try:
        product = update_product(
            product_id=product_id,
            updates=updates,
            actor_user_id=g.current_user.id,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"product": serialize_product(product)}), 200


@admin_bp.post("/products/<int:product_id>/stock")
@admin_required
def admin_adjust_stock(product_id: int):
    """Apply an atomic signed stock adjustment with an audited reason."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    delta, err = validate_strict_int(
        data.get("delta"), field_name="delta", allow_zero=False
    )
    if err:
        return jsonify({"error": err}), 400

    reason, err = validate_name(
        data.get("reason"), field_name="reason", min_len=3, max_len=255
    )
    if err:
        return jsonify({"error": err}), 400

    try:
        product = adjust_product_stock(
            product_id=product_id,
            delta=delta,
            reason=reason,
            actor_user_id=g.current_user.id,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"product": serialize_product(product)}), 200


@admin_bp.get("/products/low-stock")
@admin_required
def admin_low_stock():
    """Return products at or below the global low-stock threshold."""
    default_threshold = current_app.config.get("LOW_STOCK_THRESHOLD", 5)
    threshold, err = parse_query_int(
        request.args.get("threshold"),
        field_name="threshold",
        default=default_threshold,
        min_value=0,
    )
    if err:
        return jsonify({"error": err}), 400

    products = db.session.scalars(
        db.select(Product)
        .options(joinedload(Product.category))
        .where(Product.stock <= threshold)
        .order_by(Product.stock.asc(), Product.id.asc())
    ).all()

    return (
        jsonify(
            {
                "items": [serialize_product(p) for p in products],
                "threshold": threshold,
            }
        ),
        200,
    )


@admin_bp.get("/audit-logs")
@admin_required
def admin_list_audit_logs():
    """Return paginated audit log entries for administrators."""
    page, err = parse_query_int(
        request.args.get("page"), field_name="page", default=1, min_value=1
    )
    if err:
        return jsonify({"error": err}), 400

    per_page, err = parse_query_int(
        request.args.get("per_page"),
        field_name="per_page",
        default=20,
        min_value=1,
    )
    if err:
        return jsonify({"error": err}), 400

    max_size = current_app.config.get("MAX_PAGE_SIZE", 50)
    resolved_per_page = min(per_page, max_size)

    query = db.select(AuditLog).options(joinedload(AuditLog.actor))

    entity_type = request.args.get("entity_type")
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type.strip().lower())

    entity_id, err = parse_query_int(
        request.args.get("entity_id"), field_name="entity_id", min_value=1
    )
    if err:
        return jsonify({"error": err}), 400
    if entity_id is not None:
        query = query.where(AuditLog.entity_id == entity_id)

    action = request.args.get("action")
    if action:
        query = query.where(AuditLog.action == action.strip())

    total = int(
        db.session.scalar(sa.select(sa.func.count()).select_from(query.subquery())) or 0
    )
    total_pages = max(1, math.ceil(total / resolved_per_page)) if total > 0 else 0

    logs = db.session.scalars(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * resolved_per_page)
        .limit(resolved_per_page)
    ).all()

    return (
        jsonify(
            {
                "items": [serialize_audit_log(entry) for entry in logs],
                "page": page,
                "per_page": resolved_per_page,
                "total": total,
                "total_pages": total_pages,
            }
        ),
        200,
    )


@admin_bp.get("/orders")
@admin_required
def admin_list_orders():
    """List and filter all customer orders for administrators."""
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
        user_id=None,
        status=request.args.get("status"),
        payment_status=request.args.get("payment_status"),
        q=request.args.get("q"),
        page=page,
        per_page=per_page,
    )
    return jsonify(result), 200


@admin_bp.get("/orders/<string:order_number>")
@admin_required
def admin_get_order(order_number: str):
    """Return full order details and timeline for any order."""
    try:
        result = get_order_detail(order_number=order_number, user_id=None)
    except OrderError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200


@admin_bp.patch("/orders/<string:order_number>/status")
@admin_required
def admin_change_order_status(order_number: str):
    """Advance or cancel an order along allowed transitions."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    raw_status = data.get("status")
    if not isinstance(raw_status, str) or not raw_status.strip():
        return jsonify({"error": "status is required."}), 400
    to_status = raw_status.strip().lower()

    note = None
    if data.get("note") is not None:
        if not isinstance(data["note"], str) or len(data["note"].strip()) > 500:
            return jsonify({"error": "note must be a string up to 500 characters."}), 400
        note = data["note"].strip() or None

    raw_courier = data.get("courier_name") if "courier_name" in data else data.get("courier")
    courier_name = None
    if raw_courier is not None:
        if not isinstance(raw_courier, str) or len(raw_courier.strip()) > 100:
            return jsonify({"error": "courier_name must be a string up to 100 characters."}), 400
        courier_name = raw_courier.strip() or None

    tracking_number = None
    if data.get("tracking_number") is not None:
        if not isinstance(data["tracking_number"], str) or len(data["tracking_number"].strip()) > 100:
            return jsonify({"error": "tracking_number must be a string up to 100 characters."}), 400
        tracking_number = data["tracking_number"].strip() or None

    try:
        result = admin_update_order_status(
            order_number=order_number,
            to_status=to_status,
            admin_user_id=g.current_user.id,
            note=note,
            courier_name=courier_name,
            tracking_number=tracking_number,
        )
    except OrderError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200
