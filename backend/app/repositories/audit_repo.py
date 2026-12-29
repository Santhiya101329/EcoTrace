"""Audit log and status history persistence helpers."""
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, PickupStatusHistory
from app.utils.json_safe import as_str_id, make_json_safe


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Any = None,
    actor_id: Any = None,
    actor_role: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    safe_details = make_json_safe(details) if details is not None else {}
    if not isinstance(safe_details, dict):
        safe_details = {"value": safe_details}
    entry = AuditLog(
        actor_id=as_str_id(actor_id),
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=as_str_id(entity_id),
        details_json=safe_details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def record_status_change(
    db: Session,
    *,
    pickup_request_id: Any,
    from_status: Optional[str],
    to_status: str,
    changed_by: Any = None,
    actor_role: Optional[str] = None,
    reason: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> PickupStatusHistory:
    safe_meta = make_json_safe(metadata) if metadata is not None else {}
    if not isinstance(safe_meta, dict):
        safe_meta = {"value": safe_meta}
    entry = PickupStatusHistory(
        pickup_request_id=as_str_id(pickup_request_id) or "",
        from_status=from_status,
        to_status=to_status,
        changed_by=as_str_id(changed_by),
        actor_role=actor_role,
        reason=reason,
        metadata_json=safe_meta,
    )
    db.add(entry)
    return entry
