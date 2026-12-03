"""Export all SQLAlchemy models so Flask-Migrate discovers every table."""

from app.models.address import Address
from app.models.audit_log import AuditLog
from app.models.cart import Cart, CartItem
from app.models.category import Category
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.models.product import Product
from app.models.user import User

__all__ = [
    "Address",
    "AuditLog",
    "Cart",
    "CartItem",
    "Category",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Product",
    "User",
]
