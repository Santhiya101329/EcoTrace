"""Collector safety SOS, check-ins, trusted contacts, and admin alert management."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.rls import system_task_db
from app.models.entities import Alert, CollectorProfile, TrustedContact, User
from app.repositories.audit_repo import record_audit_log
from app.schemas.operations import (
    AlertResolveRequest,
    CheckInRequest,
    SosAlertRequest,
    TrustedContactCreateRequest,
)
from app.services.notification_service import create_notification

router = APIRouter(tags=["Safety & Alerts"])


@router.post("/safety/sos", status_code=status.HTTP_201_CREATED)
def trigger_sos(
    payload: SosAlertRequest,
    current_user: User = Depends(require_roles("collector", "admin")),
    db: Session = Depends(get_db),
):
    alert = Alert(
        user_id=current_user.id,
        assignment_id=payload.assignment_id,
        alert_type="sos",
        severity="critical",
        message=payload.message,
        latitude=payload.latitude,
        longitude=payload.longitude,
        status="open",
    )
    db.add(alert)
    db.flush()

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="safety_sos_triggered",
        entity_type="alert",
        entity_id=alert.id,
        details={"lat": payload.latitude, "lng": payload.longitude},
    )
    db.commit()
    db.refresh(alert)

    with system_task_db(db) as sys_db:
        admins = sys_db.query(User).filter(User.role == "admin", User.is_active.is_(True)).all()
        for admin in admins:
            create_notification(
                sys_db,
                user_id=admin.id,
                title="CRITICAL SOS Alert",
                body=f"Collector {current_user.full_name}: {payload.message}",
                notification_type="safety_sos",
                related_entity_type="alert",
                related_entity_id=alert.id,
            )
        if admins:
            sys_db.commit()
    return {
        "id": alert.id,
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "status": alert.status,
        "emergency_number_india": "112",
        "disclaimer": (
            "Your SOS alert has been stored for the EcoTrace admin dashboard. "
            "An SOS alert does NOT guarantee emergency service response. Call 112 directly if in immediate danger."
        ),
    }


@router.post("/safety/check-in")
def safety_check_in(
    payload: CheckInRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    prof = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if prof:
        prof.last_check_in_at = now
        if payload.latitude is not None and payload.longitude is not None:
            prof.current_latitude = payload.latitude
            prof.current_longitude = payload.longitude
            prof.last_location_at = now
    db.commit()
    return {"checked_in_at": now, "note": payload.note}


@router.get("/safety/trusted-contacts")
def list_trusted_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contacts = (
        db.query(TrustedContact)
        .filter(TrustedContact.user_id == current_user.id)
        .order_by(TrustedContact.is_primary.desc(), TrustedContact.created_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "name": c.name,
            "relationship": c.relationship,
            "phone": c.phone,
            "email": c.email,
            "is_primary": c.is_primary,
        }
        for c in contacts
    ]


@router.post("/safety/trusted-contacts", status_code=status.HTTP_201_CREATED)
def add_trusted_contact(
    payload: TrustedContactCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_primary:
        db.query(TrustedContact).filter(TrustedContact.user_id == current_user.id).update(
            {"is_primary": False}
        )
    contact = TrustedContact(
        user_id=current_user.id,
        name=payload.name.strip(),
        relationship=payload.relationship,
        phone=payload.phone.strip(),
        email=payload.email,
        is_primary=payload.is_primary,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return {"id": contact.id, "name": contact.name, "phone": contact.phone, "is_primary": contact.is_primary}


@router.get("/admin/safety-alerts")
def admin_list_safety_alerts(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    alerts = db.query(Alert).order_by(Alert.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "assignment_id": a.assignment_id,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "message": a.message,
            "latitude": a.latitude,
            "longitude": a.longitude,
            "status": a.status,
            "resolution_notes": a.resolution_notes,
            "resolved_at": a.resolved_at,
            "created_at": a.created_at,
        }
        for a in alerts
    ]


@router.post("/admin/safety-alerts/{alert_id}/resolve")
def admin_resolve_safety_alert(
    alert_id: str,
    payload: AlertResolveRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "resolved"
    alert.resolved_by = current_user.id
    alert.resolution_notes = payload.resolution_notes
    alert.resolved_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="safety_alert_resolved",
        entity_type="alert",
        entity_id=alert.id,
        details={"notes": payload.resolution_notes},
    )
    db.commit()
    return {"id": alert.id, "status": "resolved", "resolved_at": alert.resolved_at}
