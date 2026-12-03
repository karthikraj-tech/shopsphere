"""Catalog, product management, and atomic stock adjustment services."""

from __future__ import annotations

import math
from typing import Any

import sqlalchemy as sa
from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models.base import utcnow
from app.models.category import Category
from app.models.product import Product
from app.services.audit_service import record_audit_log
from app.utils.validators import slugify_text, validate_slug

# Explicit allowlist of sort options; any unknown value is rejected with 400.
ALLOWED_PRODUCT_SORTS = {
    "newest": (Product.created_at.desc(), Product.id.desc()),
    "price_asc": (Product.price_paise.asc(), Product.id.asc()),
    "price_desc": (Product.price_paise.desc(), Product.id.desc()),
    "name_asc": (Product.name.asc(), Product.id.asc()),
    "name_desc": (Product.name.desc(), Product.id.desc()),
}


class CatalogError(Exception):
    """Domain error with explicit HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards so user input matches literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def serialize_product(product: Product) -> dict[str, Any]:
    """Serialize a Product along with its category summary."""
    data = product.to_dict()
    if product.category is not None:
        data["category"] = {
            "id": product.category.id,
            "name": product.category.name,
            "slug": product.category.slug,
            "is_active": product.category.is_active,
        }
    return data


def list_products_paginated(
    *,
    public_only: bool,
    q: str | None = None,
    category_slug: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    in_stock: bool | None = None,
    is_active: bool | None = None,
    sort_key: str = "newest",
    page: int = 1,
    per_page: int | None = None,
) -> dict[str, Any]:
    """Query products with filtering, allowlisted sorting, and bounded pagination."""
    if sort_key not in ALLOWED_PRODUCT_SORTS:
        allowed = ", ".join(ALLOWED_PRODUCT_SORTS.keys())
        raise CatalogError(f"Invalid sort option. Allowed values: {allowed}.", 400)

    if min_price is not None and max_price is not None and min_price > max_price:
        raise CatalogError("min_price cannot be greater than max_price.", 400)

    default_size = current_app.config.get("DEFAULT_PAGE_SIZE", 12)
    max_size = current_app.config.get("MAX_PAGE_SIZE", 50)
    resolved_per_page = min(per_page if per_page is not None else default_size, max_size)

    query = db.select(Product).join(Category, Product.category_id == Category.id).options(
        joinedload(Product.category)
    )

    if public_only:
        query = query.where(Product.is_active.is_(True), Category.is_active.is_(True))
    elif is_active is not None:
        query = query.where(Product.is_active.is_(is_active))

    if q:
        cleaned_q = q.strip()
        if cleaned_q:
            pattern = f"%{_escape_like(cleaned_q)}%"
            query = query.where(
                sa.or_(
                    Product.name.ilike(pattern, escape="\\"),
                    Product.description.ilike(pattern, escape="\\"),
                    Product.sku.ilike(pattern, escape="\\"),
                )
            )

    if category_slug:
        query = query.where(Category.slug == category_slug.strip().lower())

    if min_price is not None:
        query = query.where(Product.price_paise >= min_price)

    if max_price is not None:
        query = query.where(Product.price_paise <= max_price)

    if in_stock is True:
        query = query.where(Product.stock > 0)
    elif in_stock is False:
        query = query.where(Product.stock == 0)

    count_stmt = sa.select(sa.func.count()).select_from(query.subquery())
    total = int(db.session.scalar(count_stmt) or 0)
    total_pages = max(1, math.ceil(total / resolved_per_page)) if total > 0 else 0

    ordered_query = query.order_by(*ALLOWED_PRODUCT_SORTS[sort_key])
    offset = (page - 1) * resolved_per_page
    items = db.session.scalars(ordered_query.offset(offset).limit(resolved_per_page)).all()

    return {
        "items": [serialize_product(item) for item in items],
        "page": page,
        "per_page": resolved_per_page,
        "total": total,
        "total_pages": total_pages,
    }


def get_public_product_by_slug(slug: str) -> Product:
    """Fetch a single active product in an active category by slug."""
    product = db.session.scalar(
        db.select(Product)
        .join(Category, Product.category_id == Category.id)
        .options(joinedload(Product.category))
        .where(
            Product.slug == slug.strip().lower(),
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
    )
    if product is None:
        raise CatalogError("Product not found.", 404)
    return product


def _resolve_slug(raw_slug: object, fallback_name: str, *, max_len: int) -> str:
    candidate = raw_slug if raw_slug is not None else slugify_text(fallback_name)
    slug, err = validate_slug(candidate, max_len=max_len)
    if err:
        raise CatalogError(err, 400)
    return slug


def create_category(
    *,
    name: str,
    raw_slug: object,
    description: str | None,
    is_active: bool,
    actor_user_id: int,
) -> Category:
    """Create a product category and write an audit log entry."""
    slug = _resolve_slug(raw_slug, name, max_len=120)
    category = Category(
        name=name,
        slug=slug,
        description=description,
        is_active=is_active,
    )
    db.session.add(category)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise CatalogError("Category name or slug already exists.", 409) from exc

    record_audit_log(
        actor_user_id=actor_user_id,
        action="category.create",
        entity_type="category",
        entity_id=category.id,
        details={"name": category.name, "slug": category.slug, "is_active": category.is_active},
    )
    db.session.commit()
    return category


def update_category(
    *,
    category_id: int,
    updates: dict[str, Any],
    actor_user_id: int,
) -> Category:
    """Edit, deactivate, or reactivate a category with audit logging."""
    category = db.session.get(Category, category_id)
    if category is None:
        raise CatalogError("Category not found.", 404)

    changes: dict[str, Any] = {}
    for field in ("name", "slug", "description", "is_active"):
        if field in updates:
            old_val = getattr(category, field)
            new_val = updates[field]
            if old_val != new_val:
                changes[field] = {"from": old_val, "to": new_val}
                setattr(category, field, new_val)

    if not changes:
        return category

    action = "category.update"
    if "is_active" in changes:
        action = "category.reactivate" if category.is_active else "category.deactivate"

    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise CatalogError("Category name or slug already exists.", 409) from exc

    record_audit_log(
        actor_user_id=actor_user_id,
        action=action,
        entity_type="category",
        entity_id=category.id,
        details=changes,
    )
    db.session.commit()
    return category


def create_product(
    *,
    category_id: int,
    name: str,
    raw_slug: object,
    description: str,
    sku: str,
    price_paise: int,
    stock: int,
    image_url: str | None,
    is_active: bool,
    actor_user_id: int,
) -> Product:
    """Create a product and log creation in audit_logs."""
    category = db.session.get(Category, category_id)
    if category is None:
        raise CatalogError("Category not found.", 404)

    slug = _resolve_slug(raw_slug, name, max_len=220)
    product = Product(
        category_id=category_id,
        name=name,
        slug=slug,
        description=description,
        sku=sku,
        price_paise=price_paise,
        stock=stock,
        image_url=image_url,
        is_active=is_active,
    )
    db.session.add(product)
    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise CatalogError("Product slug or SKU already exists.", 409) from exc

    record_audit_log(
        actor_user_id=actor_user_id,
        action="product.create",
        entity_type="product",
        entity_id=product.id,
        details={
            "name": product.name,
            "slug": product.slug,
            "sku": product.sku,
            "price_paise": product.price_paise,
            "initial_stock": product.stock,
            "is_active": product.is_active,
        },
    )
    db.session.commit()
    db.session.refresh(product)
    return product


def update_product(
    *,
    product_id: int,
    updates: dict[str, Any],
    actor_user_id: int,
) -> Product:
    """Edit, deactivate, or reactivate a product without touching stock."""
    product = db.session.scalar(
        db.select(Product).options(joinedload(Product.category)).where(Product.id == product_id)
    )
    if product is None:
        raise CatalogError("Product not found.", 404)

    if "category_id" in updates and db.session.get(Category, updates["category_id"]) is None:
        raise CatalogError("Category not found.", 404)

    changes: dict[str, Any] = {}
    for field in (
        "category_id",
        "name",
        "slug",
        "description",
        "sku",
        "price_paise",
        "image_url",
        "is_active",
    ):
        if field in updates:
            old_val = getattr(product, field)
            new_val = updates[field]
            if old_val != new_val:
                changes[field] = {"from": old_val, "to": new_val}
                setattr(product, field, new_val)

    if not changes:
        return product

    action = "product.update"
    if "is_active" in changes and len(changes) == 1:
        action = "product.reactivate" if product.is_active else "product.deactivate"

    try:
        db.session.flush()
    except IntegrityError as exc:
        db.session.rollback()
        raise CatalogError("Product slug or SKU already exists.", 409) from exc

    record_audit_log(
        actor_user_id=actor_user_id,
        action=action,
        entity_type="product",
        entity_id=product.id,
        details=changes,
    )
    db.session.commit()
    db.session.refresh(product)
    return product


def adjust_product_stock(
    *,
    product_id: int,
    delta: int,
    reason: str,
    actor_user_id: int,
) -> Product:
    """Atomically apply a signed stock change and log it in audit_logs."""
    product = db.session.scalar(
        db.select(Product).options(joinedload(Product.category)).where(Product.id == product_id)
    )
    if product is None:
        raise CatalogError("Product not found.", 404)

    stmt = (
        sa.update(Product)
        .where(Product.id == product_id, Product.stock + delta >= 0)
        .values(stock=Product.stock + delta, updated_at=utcnow())
    )
    result = db.session.execute(stmt)
    if result.rowcount == 0:
        db.session.rollback()
        raise CatalogError("Insufficient stock. Stock cannot go below zero.", 409)

    db.session.expire(product)
    updated = db.session.scalar(
        db.select(Product).options(joinedload(Product.category)).where(Product.id == product_id)
    )
    assert updated is not None

    record_audit_log(
        actor_user_id=actor_user_id,
        action="product.stock_adjust",
        entity_type="product",
        entity_id=updated.id,
        details={
            "sku": updated.sku,
            "delta": delta,
            "previous_stock": updated.stock - delta,
            "new_stock": updated.stock,
            "reason": reason,
        },
    )
    db.session.commit()
    return updated
