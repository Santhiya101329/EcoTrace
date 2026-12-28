"""Authorized Recycler facility routes.
CRITICAL: Recyclers can NEVER mark certificates as 'verified' — only Admin may verify.
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.entities import Certificate, Item, PickupRequest, RecyclerProfile, User
from app.repositories.audit_repo import record_audit_log, record_status_change
from app.schemas.operations import (
    CertificateCreateRequest,
    RecyclerProcessingRequest,
    RecyclerReceiveRequest,
)
from app.services.notification_service import create_notification
from app.services.storage_service import save_upload_file, validate_and_read_upload
from app.utils.crypto import generate_certificate_number

router = APIRouter(prefix="/recycler", tags=["Recycler"])


def _get_recycler_profile(db: Session, user: User) -> RecyclerProfile:
    rec = db.query(RecyclerProfile).filter(RecyclerProfile.user_id == user.id).first()
    if not rec:
        raise HTTPException(status_code=403, detail="No authorized recycler profile linked to this account.")
    if not rec.is_authorized:
        raise HTTPException(status_code=403, detail="Recycler facility is awaiting admin authorization.")
    return rec


@router.get("/records")
def list_recycler_records(
    current_user: User = Depends(require_roles("recycler", "admin")),
    db: Session = Depends(get_db),
):
    if current_user.role == "admin":
        pickups = (
            db.query(PickupRequest)
            .filter(PickupRequest.status.in_(["collected", "received", "processed"]))
            .order_by(PickupRequest.updated_at.desc())
            .all()
        )
    else:
        rec = _get_recycler_profile(db, current_user)
        pickups = (
            db.query(PickupRequest)
            .filter(
                PickupRequest.assigned_recycler_id == rec.id,
                PickupRequest.status.in_(["collected", "received", "processed"]),
            )
            .order_by(PickupRequest.updated_at.desc())
            .all()
        )

    out = []
    for p in pickups:
        for item in p.items:
            certs = db.query(Certificate).filter(Certificate.item_id == item.id).all()
            out.append(
                {
                    "id": item.id,
                    "pickup_request_id": p.id,
                    "request_code": p.request_code,
                    "qr_id": item.qr_id,
                    "category": item.category,
                    "item_name": item.item_name,
                    "expected_quantity": item.quantity,
                    "received_quantity": item.received_quantity,
                    "actual_weight_kg": item.actual_weight_kg,
                    "weight_verified": item.weight_verified,
                    "status": item.passport_status,
                    "processing_notes": item.processing_notes,
                    "received_at": item.received_at,
                    "processed_at": item.processed_at,
                    "certificates": [
                        {
                            "id": c.id,
                            "certificate_number": c.certificate_number,
                            "file_name": c.file_name,
                            "file_url": c.file_url,
                            "status": c.status,
                            "processing_method": c.processing_method,
                            "verification_notes": c.verification_notes,
                            "created_at": c.created_at,
                        }
                        for c in certs
                    ],
                }
            )
    return out


@router.post("/records/{record_id}/receive")
def receive_item(
    record_id: str,
    payload: RecyclerReceiveRequest,
    current_user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    rec = _get_recycler_profile(db, current_user)
    item = (
        db.query(Item)
        .filter((Item.id == record_id) | (Item.pickup_request_id == record_id) | (Item.qr_id == record_id.upper()))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item record not found.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
    if not pickup or pickup.assigned_recycler_id != rec.id:
        raise HTTPException(status_code=403, detail="This item is not assigned to your recycler facility.")
    if pickup.status != "collected":
        raise HTTPException(status_code=409, detail=f"Item must be 'collected' before receipt (current: '{pickup.status}').")

    now = datetime.now(timezone.utc)
    item.received_quantity = payload.received_quantity
    item.received_at = now
    item.passport_status = "received"
    if payload.actual_measured_weight_kg is not None:
        item.actual_weight_kg = payload.actual_measured_weight_kg
        item.weight_verified = True
        pickup.actual_measured_weight_kg = payload.actual_measured_weight_kg
        pickup.weight_verification_status = "verified"

    old = pickup.status
    pickup.status = "received"

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old,
        to_status="received",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=payload.notes or f"Received physically at {rec.facility_name}.",
        metadata={
            "received_quantity": payload.received_quantity,
            "actual_measured_weight_kg": payload.actual_measured_weight_kg,
        },
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="recycler_item_received",
        entity_type="item",
        entity_id=item.id,
        details={"facility": rec.facility_name, "received_quantity": payload.received_quantity},
    )
    create_notification(
        db,
        user_id=pickup.customer_id,
        title=f"Item received by recycler: {pickup.request_code}",
        body=f"{rec.facility_name} has confirmed physical receipt of your e-waste.",
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    db.commit()
    return {
        "item_id": item.id,
        "status": "received",
        "received_quantity": item.received_quantity,
        "actual_weight_kg": item.actual_weight_kg,
        "weight_verified": item.weight_verified,
    }


@router.post("/records/{record_id}/processing")
def update_processing(
    record_id: str,
    payload: RecyclerProcessingRequest,
    current_user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    rec = _get_recycler_profile(db, current_user)
    item = (
        db.query(Item)
        .filter((Item.id == record_id) | (Item.pickup_request_id == record_id))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item record not found.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
    if not pickup or pickup.assigned_recycler_id != rec.id:
        raise HTTPException(status_code=403, detail="Item is not assigned to your facility.")
    if pickup.status != "received":
        raise HTTPException(status_code=409, detail="Item must be physically received before marking as processed.")

    now = datetime.now(timezone.utc)
    item.processing_notes = payload.processing_notes
    item.processed_at = now
    item.passport_status = "processed"
    if payload.actual_measured_weight_kg is not None:
        item.actual_weight_kg = payload.actual_measured_weight_kg
        item.weight_verified = True
        pickup.actual_measured_weight_kg = payload.actual_measured_weight_kg
        pickup.weight_verification_status = "verified"

    old = pickup.status
    pickup.status = "processed"
    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old,
        to_status="processed",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=payload.processing_notes,
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="recycler_item_processed",
        entity_type="item",
        entity_id=item.id,
        details={"processing_notes": payload.processing_notes},
    )
    db.commit()
    return {"item_id": item.id, "status": "processed", "processed_at": now}


@router.post("/records/{record_id}/certificate")
def upload_certificate_metadata(
    record_id: str,
    payload: CertificateCreateRequest,
    current_user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    rec = _get_recycler_profile(db, current_user)
    item = (
        db.query(Item)
        .filter((Item.id == record_id) | (Item.pickup_request_id == record_id))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item record not found.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
    if not pickup or pickup.assigned_recycler_id != rec.id:
        raise HTTPException(status_code=403, detail="Item is not assigned to your facility.")
    if pickup.status != "processed":
        raise HTTPException(status_code=409, detail="Upload certificate only after processing is recorded.")

    # Force pending_verification server-side — recyclers can NEVER self-verify!
    cert = Certificate(
        item_id=item.id,
        recycler_id=rec.id,
        certificate_number=generate_certificate_number(),
        file_url=payload.file_url,
        file_name=payload.file_name,
        status="pending_verification",
        processing_method=payload.processing_method,
    )
    db.add(cert)
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="certificate_uploaded",
        entity_type="certificate",
        entity_id=item.id,
        details={"certificate_number": cert.certificate_number, "status": "pending_verification"},
    )
    db.commit()
    db.refresh(cert)
    return {
        "id": cert.id,
        "certificate_number": cert.certificate_number,
        "status": cert.status,
        "note": "Certificate is pending Admin verification before appearing as verified to the customer.",
    }


@router.post("/records/{record_id}/certificate-file")
async def upload_certificate_file(
    record_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("recycler")),
    db: Session = Depends(get_db),
):
    rec = _get_recycler_profile(db, current_user)
    item = (
        db.query(Item)
        .filter((Item.id == record_id) | (Item.pickup_request_id == record_id))
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item record not found.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
    if not pickup or pickup.assigned_recycler_id != rec.id:
        raise HTTPException(status_code=403, detail="Item is not assigned to your facility.")

    content, content_type = await validate_and_read_upload(file, allow_pdf=True)
    file_url, saved_name = await save_upload_file(content, content_type, folder="certs")

    cert = Certificate(
        item_id=item.id,
        recycler_id=rec.id,
        certificate_number=generate_certificate_number(),
        file_url=file_url,
        file_name=file.filename or saved_name,
        status="pending_verification",
        processing_method="Authorized Material Recovery",
    )
    db.add(cert)
    db.commit()
    db.refresh(cert)
    return {
        "id": cert.id,
        "certificate_number": cert.certificate_number,
        "file_url": cert.file_url,
        "status": cert.status,
    }
