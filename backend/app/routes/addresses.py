"""Customer shipping address blueprint with strict ownership checks."""

from __future__ import annotations

import sqlalchemy as sa
from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models.address import Address
from app.utils.decorators import login_required
from app.utils.validators import validate_name

addresses_bp = Blueprint("addresses", __name__, url_prefix="/api/addresses")


def _json_body() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _validate_optional_str(
    value: object, *, field_name: str, max_len: int
) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, f"{field_name} must be a string."
    cleaned = value.strip()
    if len(cleaned) > max_len:
        return None, f"{field_name} must be at most {max_len} characters."
    return cleaned or None, None


@addresses_bp.get("")
@login_required
def list_addresses():
    """Return only the current user's saved addresses."""
    addresses = db.session.scalars(
        db.select(Address)
        .where(Address.user_id == g.current_user.id)
        .order_by(Address.is_default.desc(), Address.id.desc())
    ).all()
    return jsonify({"addresses": [addr.to_dict() for addr in addresses]}), 200


@addresses_bp.post("")
@login_required
def create_address():
    """Create a shipping address owned by the current user."""
    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    full_name, err = validate_name(
        data.get("full_name"), field_name="full_name", min_len=2, max_len=120
    )
    if err:
        return jsonify({"error": err}), 400

    phone, err = validate_name(
        data.get("phone"), field_name="phone", min_len=7, max_len=20
    )
    if err:
        return jsonify({"error": err}), 400

    line1, err = validate_name(
        data.get("line1"), field_name="line1", min_len=3, max_len=255
    )
    if err:
        return jsonify({"error": err}), 400

    line2, err = _validate_optional_str(
        data.get("line2"), field_name="line2", max_len=255
    )
    if err:
        return jsonify({"error": err}), 400

    city, err = validate_name(
        data.get("city"), field_name="city", min_len=2, max_len=100
    )
    if err:
        return jsonify({"error": err}), 400

    state, err = validate_name(
        data.get("state"), field_name="state", min_len=2, max_len=100
    )
    if err:
        return jsonify({"error": err}), 400

    postal_code, err = validate_name(
        data.get("postal_code"), field_name="postal_code", min_len=4, max_len=20
    )
    if err:
        return jsonify({"error": err}), 400

    country_raw = data.get("country", "India")
    country, err = validate_name(
        country_raw, field_name="country", min_len=2, max_len=60
    )
    if err:
        return jsonify({"error": err}), 400

    is_default = data.get("is_default", False)
    if not isinstance(is_default, bool):
        return jsonify({"error": "is_default must be a boolean."}), 400

    has_existing = (
        db.session.scalar(
            db.select(Address.id).where(Address.user_id == g.current_user.id).limit(1)
        )
        is not None
    )
    if not has_existing:
        is_default = True

    if is_default:
        db.session.execute(
            sa.update(Address)
            .where(Address.user_id == g.current_user.id)
            .values(is_default=False)
        )

    address = Address(
        user_id=g.current_user.id,
        full_name=full_name,
        phone=phone,
        line1=line1,
        line2=line2,
        city=city,
        state=state,
        postal_code=postal_code,
        country=country,
        is_default=is_default,
    )
    db.session.add(address)
    db.session.commit()
    return jsonify({"address": address.to_dict()}), 201


@addresses_bp.patch("/<int:address_id>")
@login_required
def update_address(address_id: int):
    """Edit an address owned by the current user."""
    address = db.session.scalar(
        db.select(Address).where(
            Address.id == address_id, Address.user_id == g.current_user.id
        )
    )
    if address is None:
        return jsonify({"error": "Address not found."}), 404

    data = _json_body()
    if data is None:
        return jsonify({"error": "Invalid JSON request body."}), 400

    field_rules = {
        "full_name": (2, 120),
        "phone": (7, 20),
        "line1": (3, 255),
        "city": (2, 100),
        "state": (2, 100),
        "postal_code": (4, 20),
        "country": (2, 60),
    }
    for field, (min_len, max_len) in field_rules.items():
        if field in data:
            val, err = validate_name(
                data[field], field_name=field, min_len=min_len, max_len=max_len
            )
            if err:
                return jsonify({"error": err}), 400
            setattr(address, field, val)

    if "line2" in data:
        line2, err = _validate_optional_str(
            data["line2"], field_name="line2", max_len=255
        )
        if err:
            return jsonify({"error": err}), 400
        address.line2 = line2

    if "is_default" in data:
        if not isinstance(data["is_default"], bool):
            return jsonify({"error": "is_default must be a boolean."}), 400
        if data["is_default"]:
            db.session.execute(
                sa.update(Address)
                .where(
                    Address.user_id == g.current_user.id,
                    Address.id != address.id,
                )
                .values(is_default=False)
            )
        address.is_default = data["is_default"]

    db.session.commit()
    return jsonify({"address": address.to_dict()}), 200


@addresses_bp.delete("/<int:address_id>")
@login_required
def delete_address(address_id: int):
    """Delete an address owned by the current user."""
    address = db.session.scalar(
        db.select(Address).where(
            Address.id == address_id, Address.user_id == g.current_user.id
        )
    )
    if address is None:
        return jsonify({"error": "Address not found."}), 404

    db.session.delete(address)
    db.session.commit()
    return jsonify({"message": "Address deleted."}), 200
