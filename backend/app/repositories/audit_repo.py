"""Audit log and status history persistence helpers."""
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, PickupStatusHistory


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor_id: Optional[str] = None,
    actor_role: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details_json=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def record_status_change(
    db: Session,
    *,
    pickup_request_id: str,
    from_status: Optional[str],
    to_status: str,
    changed_by: Optional[str] = None,
    actor_role: Optional[str] = None,
    reason: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> PickupStatusHistory:
    entry = PickupStatusHistory(
        pickup_request_id=pickup_request_id,
        from_status=from_status,
        to_status=to_status,
        changed_by=changed_by,
        actor_role=actor_role,
        reason=reason,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry
