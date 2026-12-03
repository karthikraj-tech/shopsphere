"""Reusable input validation and normalization helpers."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LOCAL_IMAGE_PATH_REGEX = re.compile(r"^/images/[A-Za-z0-9._/-]+$")


def normalize_email(raw_email: object) -> str:
    """Normalize an email address by stripping whitespace and lowercasing."""
    if not isinstance(raw_email, str):
        return ""
    return raw_email.strip().lower()


def validate_email(email: str) -> str | None:
    """Return an error message if email is invalid, otherwise None."""
    if not email:
        return "Email is required."
    if len(email) > 255 or not EMAIL_REGEX.match(email):
        return "Please enter a valid email address."
    return None


def validate_name(
    raw_name: object,
    *,
    field_name: str = "Name",
    min_len: int = 2,
    max_len: int = 120,
) -> tuple[str | None, str | None]:
    """Validate and strip a display or entity name."""
    if not isinstance(raw_name, str):
        return None, f"{field_name} is required."
    cleaned = raw_name.strip()
    if len(cleaned) < min_len or len(cleaned) > max_len:
        return None, f"{field_name} must be between {min_len} and {max_len} characters."
    return cleaned, None


def validate_password(raw_password: object) -> str | None:
    """Validate password complexity requirements."""
    if not isinstance(raw_password, str) or not raw_password:
        return "Password is required."
    if len(raw_password) < 8:
        return "Password must be at least 8 characters long."
    if len(raw_password) > 128:
        return "Password must be at most 128 characters long."
    if not raw_password.strip():
        return "Password cannot be blank spaces."
    return None


def slugify_text(text: str) -> str:
    """Build a URL-safe lowercase slug from a name."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.strip().lower())
    return cleaned.strip("-")


def validate_slug(raw_slug: object, *, max_len: int = 120) -> tuple[str | None, str | None]:
    """Validate a lowercase hyphenated slug."""
    if not isinstance(raw_slug, str):
        return None, "Slug must be a string."
    cleaned = raw_slug.strip().lower()
    if not cleaned or len(cleaned) > max_len or not SLUG_REGEX.match(cleaned):
        return None, "Slug must contain only lowercase letters, numbers, and single hyphens."
    return cleaned, None


def validate_strict_int(
    value: object,
    *,
    field_name: str,
    min_value: int | None = None,
    allow_zero: bool = True,
) -> tuple[int | None, str | None]:
    """Validate an integer JSON value (rejecting booleans, floats, and strings)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None, f"{field_name} must be an integer."
    if not allow_zero and value == 0:
        return None, f"{field_name} cannot be zero."
    if min_value is not None and value < min_value:
        return None, f"{field_name} must be at least {min_value}."
    return value, None


def validate_image_url(raw_url: object) -> tuple[str | None, str | None]:
    """Validate an image URL as HTTPS or a safe local /images/ frontend path.

    Never fetches or opens the URL.
    """
    if raw_url is None:
        return None, None
    if not isinstance(raw_url, str):
        return None, "Image URL must be a string."
    cleaned = raw_url.strip()
    if not cleaned:
        return None, None
    if len(cleaned) > 500 or any(ch.isspace() for ch in cleaned) or "\\" in cleaned:
        return None, "Invalid image URL format."

    parsed = urlsplit(cleaned)
    if parsed.scheme:
        if parsed.scheme.lower() != "https" or not parsed.netloc or parsed.username or parsed.password:
            return None, "Image URL must use https:// or a local /images/ path."
        return cleaned, None

    # Local frontend path under frontend/public/images/
    if parsed.netloc or ".." in cleaned or "//" in cleaned:
        return None, "Local image path must be a safe /images/... path."
    if not LOCAL_IMAGE_PATH_REGEX.match(cleaned):
        return None, "Image URL must use https:// or a local /images/ path."
    return cleaned, None


def parse_query_int(
    raw: str | None,
    *,
    field_name: str,
    default: int | None = None,
    min_value: int | None = None,
) -> tuple[int | None, str | None]:
    """Parse an integer query parameter with bounds checking."""
    if raw is None or raw == "":
        return default, None
    try:
        value = int(raw)
    except ValueError:
        return None, f"{field_name} must be an integer."
    if min_value is not None and value < min_value:
        return None, f"{field_name} must be at least {min_value}."
    return value, None


def parse_query_bool(raw: str | None, *, field_name: str) -> tuple[bool | None, str | None]:
    """Parse a boolean query parameter ('true'/'1' or 'false'/'0')."""
    if raw is None or raw == "":
        return None, None
    lowered = raw.strip().lower()
    if lowered in ("true", "1"):
        return True, None
    if lowered in ("false", "0"):
        return False, None
    return None, f"{field_name} must be true or false."
