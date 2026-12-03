"""Audit log service helpers."""

from __future__ import annotations

from typing import Any

from flask import request

from app.extensions import db
from app.models.audit_log import AuditLog


def record_audit_log(
    *,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Append an AuditLog row to the current database transaction."""
    resolved_ip = ip_address
    if resolved_ip is None:
        try:
            resolved_ip = request.remote_addr
        except RuntimeError:
            resolved_ip = None

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=resolved_ip,
    )
    db.session.add(entry)
    return entry


def serialize_audit_log(entry: AuditLog) -> dict[str, Any]:
    """Serialize an AuditLog record for admin inspection."""
    return {
        "id": entry.id,
        "actor_user_id": entry.actor_user_id,
        "actor_email": entry.actor.email if entry.actor else None,
        "action": entry.action,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "details": entry.details,
        "ip_address": entry.ip_address,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }
