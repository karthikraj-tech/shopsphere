"""Public catalog blueprint: categories, product listing, and product detail."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models.category import Category
from app.services.catalog_service import (
    CatalogError,
    get_public_product_by_slug,
    list_products_paginated,
    serialize_product,
)
from app.utils.validators import parse_query_bool, parse_query_int

catalog_bp = Blueprint("catalog", __name__, url_prefix="/api")


@catalog_bp.get("/categories")
def list_public_categories():
    """Return active product categories sorted alphabetically."""
    categories = db.session.scalars(
        db.select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.name.asc())
    ).all()
    return jsonify({"categories": [cat.to_dict() for cat in categories]}), 200


@catalog_bp.get("/products")
def list_public_products():
    """Search, filter, sort, and paginate active products."""
    min_price, err = parse_query_int(
        request.args.get("min_price"), field_name="min_price", min_value=0
    )
    if err:
        return jsonify({"error": err}), 400

    max_price, err = parse_query_int(
        request.args.get("max_price"), field_name="max_price", min_value=0
    )
    if err:
        return jsonify({"error": err}), 400

    in_stock, err = parse_query_bool(
        request.args.get("in_stock"), field_name="in_stock"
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
            public_only=True,
            q=request.args.get("q"),
            category_slug=request.args.get("category"),
            min_price=min_price,
            max_price=max_price,
            in_stock=in_stock,
            sort_key=sort_key,
            page=page,
            per_page=per_page,
        )
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify(result), 200


@catalog_bp.get("/products/<string:slug>")
def get_public_product(slug: str):
    """Return a single active product by slug."""
    try:
        product = get_public_product_by_slug(slug)
    except CatalogError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"product": serialize_product(product)}), 200
