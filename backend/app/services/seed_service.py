"""Idempotent demo catalog seeding service."""

from __future__ import annotations

import sqlalchemy as sa

from app.extensions import db
from app.models.category import Category
from app.models.product import Product

DEMO_CATEGORIES = [
    {
        "name": "Electronics",
        "slug": "electronics",
        "description": "Everyday gadgets, audio gear, and desk tech.",
    },
    {
        "name": "Home & Kitchen",
        "slug": "home-kitchen",
        "description": "Practical essentials for cooking, brewing, and home comfort.",
    },
    {
        "name": "Books & Stationery",
        "slug": "books-stationery",
        "description": "Developer guides, notebooks, and desk writing tools.",
    },
    {
        "name": "Fashion & Accessories",
        "slug": "fashion-accessories",
        "description": "Daily wear, bags, and travel accessories.",
    },
    {
        "name": "Fitness & Outdoors",
        "slug": "fitness-outdoors",
        "description": "Workout gear, hydration bottles, and outdoor equipment.",
    },
]

DEMO_PRODUCTS = [
    # Electronics (5)
    ("electronics", "Astra Wireless Earbuds", "astra-wireless-earbuds", "ELC-001", 249900, 18, "Compact Bluetooth 5.3 earbuds with 28-hour charging case."),
    ("electronics", "Lumen Mechanical Keyboard", "lumen-mechanical-keyboard", "ELC-002", 429900, 12, "Tenkeyless hot-swappable mechanical keyboard with tactile switches."),
    ("electronics", "Pulse 65W GaN Charger", "pulse-65w-gan-charger", "ELC-003", 189900, 25, "Dual-port USB-C fast charger for laptops and phones."),
    ("electronics", "Glide Ergonomic Mouse", "glide-ergonomic-mouse", "ELC-004", 159900, 4, "Quiet wireless mouse with adjustable DPI and thumb rest."),
    ("electronics", "Nova USB-C Hub 7-in-1", "nova-usb-c-hub-7-in-1", "ELC-005", 219900, 0, "HDMI 4K, SD card reader, and 100W pass-through adapter."),
    # Home & Kitchen (5)
    ("home-kitchen", "BrewCraft Pour-Over Kettle", "brewcraft-pour-over-kettle", "HMK-001", 179900, 14, "Gooseneck stainless steel kettle for steady coffee pouring."),
    ("home-kitchen", "Cedar Bamboo Cutting Board", "cedar-bamboo-cutting-board", "HMK-002", 79900, 30, "Reversible bamboo chopping board with juice groove."),
    ("home-kitchen", "Mist Ceramic Mug Set", "mist-ceramic-mug-set", "HMK-003", 99900, 20, "Set of 2 matte stoneware 320ml coffee mugs."),
    ("home-kitchen", "Crisp Digital Kitchen Scale", "crisp-digital-kitchen-scale", "HMK-004", 64900, 3, "1g-precision stainless food scale with tare button."),
    ("home-kitchen", "Terra Insulated Lunch Box", "terra-insulated-lunch-box", "HMK-005", 119900, 16, "Leak-resistant 3-compartment stainless tiffin box."),
    # Books & Stationery (5)
    ("books-stationery", "Clean Python Handbook", "clean-python-handbook", "BKS-001", 59900, 40, "Practical patterns for writing readable and testable Python."),
    ("books-stationery", "System Design Sketchbook", "system-design-sketchbook", "BKS-002", 69900, 22, "Illustrated guide to APIs, databases, and scaling basics."),
    ("books-stationery", "Grid Dot Hardcover Notebook", "grid-dot-hardcover-notebook", "BKS-003", 34900, 50, "A5 120gsm dotted journal with lay-flat binding."),
    ("books-stationery", "Fineliner Pen Pack (6)", "fineliner-pen-pack-6", "BKS-004", 24900, 35, "Quick-dry archival ink pens in 0.4mm tip."),
    ("books-stationery", "Oak Desk Organizer Tray", "oak-desk-organizer-tray", "BKS-005", 89900, 5, "Minimalist wooden desk tray for pens, notes, and cables."),
    # Fashion & Accessories (5)
    ("fashion-accessories", "Metro Laptop Backpack 20L", "metro-laptop-backpack-20l", "FSH-001", 279900, 15, "Water-resistant daily commuter backpack fitting 15-inch laptops."),
    ("fashion-accessories", "Breeze Cotton Crew Tee", "breeze-cotton-crew-tee", "FSH-002", 59900, 45, "100% combed cotton breathable everyday t-shirt."),
    ("fashion-accessories", "Classic Canvas Tote", "classic-canvas-tote", "FSH-003", 49900, 28, "Heavyweight 14oz cotton tote bag with inner pocket."),
    ("fashion-accessories", "Drift Polarized Sunglasses", "drift-polarized-sunglasses", "FSH-004", 129900, 9, "Lightweight UV400 polarized sunglasses with hard case."),
    ("fashion-accessories", "Summit Knit Beanie", "summit-knit-beanie", "FSH-005", 44900, 2, "Soft ribbed knit cap for chilly mornings."),
    # Fitness & Outdoors (5)
    ("fitness-outdoors", "FlexGrip Yoga Mat 6mm", "flexgrip-yoga-mat-6mm", "FIT-001", 139900, 19, "Non-slip TPE exercise mat with carry strap."),
    ("fitness-outdoors", "HydroPeak Steel Bottle 1L", "hydropeak-steel-bottle-1l", "FIT-002", 79900, 32, "Double-wall vacuum insulated stainless water bottle."),
    ("fitness-outdoors", "Stride Resistance Band Set", "stride-resistance-band-set", "FIT-003", 69900, 24, "Set of 3 fabric resistance bands from light to heavy."),
    ("fitness-outdoors", "Aero Jump Rope", "aero-jump-rope", "FIT-004", 39900, 27, "Ball-bearing adjustable speed skipping rope."),
    ("fitness-outdoors", "Trailhead Compact Daypack", "trailhead-compact-daypack", "FIT-005", 169900, 0, "Packable 15L ripstop nylon daypack for day hikes."),
]


def seed_demo_catalog() -> dict[str, int]:
    """Insert 5 demo categories and 25 demo products if missing.

    Existing categories (matched by slug) and products (matched by sku or slug)
    are preserved without duplicates or stock resets.
    """
    categories_created = 0
    products_created = 0
    category_map: dict[str, Category] = {}

    for cat_data in DEMO_CATEGORIES:
        category = db.session.scalar(
            db.select(Category).where(Category.slug == cat_data["slug"])
        )
        if category is None:
            category = Category(
                name=cat_data["name"],
                slug=cat_data["slug"],
                description=cat_data["description"],
                is_active=True,
            )
            db.session.add(category)
            db.session.flush()
            categories_created += 1
        category_map[cat_data["slug"]] = category

    for cat_slug, name, slug, sku, price_paise, stock, description in DEMO_PRODUCTS:
        existing = db.session.scalar(
            db.select(Product).where(sa.or_(Product.sku == sku, Product.slug == slug))
        )
        if existing is not None:
            continue

        product = Product(
            category_id=category_map[cat_slug].id,
            name=name,
            slug=slug,
            sku=sku,
            price_paise=price_paise,
            stock=stock,
            description=description,
            image_url=f"/images/demo/{cat_slug}.svg",
            is_active=True,
        )
        db.session.add(product)
        products_created += 1

    db.session.commit()
    return {
        "categories_created": categories_created,
        "products_created": products_created,
    }
