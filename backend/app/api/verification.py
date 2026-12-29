"""Image validation, authorized private signed URLs, and redacted public QR passport routes."""
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.rls import system_task_db
from app.models.entities import (
    Assignment,
    Certificate,
    Handover,
    Item,
    PickupRequest,
    PickupStatusHistory,
    RecyclerProfile,
    User,
)
from app.services.image_verification import verify_item_image
from app.services.qr_service import generate_qr_data_url
from app.services.storage_service import (
    resolve_authorized_file_url,
    save_upload_file,
    validate_and_read_upload,
)

router = APIRouter(tags=["Verification & Passports"])


@router.post("/validation/image")
async def validate_image_endpoint(
    category: str = Form(...),
    item_name: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"imgval:{current_user.id}", max_requests=20, window_seconds=60)
    content, content_type = await validate_and_read_upload(file, allow_pdf=False)

    with system_task_db(db) as sys_db:
        verification = verify_item_image(
            db=sys_db,
            selected_category=category,
            item_name=item_name,
            filename=file.filename or "upload.jpg",
            content=content,
        )
    photo_ref, saved_name = await save_upload_file(content, content_type, folder="items")
    signed_preview_url = await resolve_authorized_file_url(photo_ref, expires_in=1800)
    return {
        "photo_url": photo_ref,
        "signed_preview_url": signed_preview_url,
        "saved_filename": saved_name,
        **verification,
    }


@router.get("/files/signed-url")
async def get_signed_file_url(
    pickup_id: str | None = None,
    certificate_id: str | None = None,
    kind: Literal["item", "evidence"] = "item",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Issues a short-lived signed URL ONLY after verifying role + resource ownership."""
    if pickup_id:
        pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
        if not pickup:
            raise HTTPException(status_code=404, detail="Pickup request not found.")
        target_ref = pickup.photo_url
        if kind == "evidence":
            handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
            target_ref = handover.evidence_photo_url if handover else None
        if not target_ref:
            raise HTTPException(status_code=404, detail="Pickup photo not found.")
        allowed = current_user.role == "admin" or pickup.customer_id == current_user.id
        if not allowed and current_user.role == "collector":
            allowed = (
                db.query(Assignment)
                .filter(Assignment.pickup_request_id == pickup.id, Assignment.collector_id == current_user.id)
                .first()
                is not None
            )
        if not allowed and current_user.role == "recycler" and current_user.recycler_profile:
            allowed = pickup.assigned_recycler_id == current_user.recycler_profile.id
        if not allowed:
            raise HTTPException(status_code=403, detail="Not authorized to access this pickup photo.")
        signed = await resolve_authorized_file_url(target_ref, expires_in=900)
        if not signed:
            raise HTTPException(status_code=502, detail="Unable to generate signed storage URL right now.")
        return {"signed_url": signed, "expires_in": 900}

    if certificate_id:
        cert = db.query(Certificate).filter(Certificate.id == certificate_id).first()
        if not cert:
            raise HTTPException(status_code=404, detail="Certificate not found.")
        item = db.query(Item).filter(Item.id == cert.item_id).first()
        pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first() if item else None
        allowed = current_user.role == "admin"
        if not allowed and current_user.role == "recycler" and current_user.recycler_profile:
            allowed = cert.recycler_id == current_user.recycler_profile.id
        if not allowed and current_user.role == "customer" and pickup:
            allowed = pickup.customer_id == current_user.id and cert.status == "verified"
        if not allowed:
            raise HTTPException(status_code=403, detail="Not authorized to access this certificate file.")
        signed = await resolve_authorized_file_url(cert.file_url, expires_in=900)
        if not signed:
            raise HTTPException(status_code=502, detail="Unable to generate signed storage URL right now.")
        return {"signed_url": signed, "expires_in": 900}

    raise HTTPException(status_code=400, detail="Provide pickup_id or certificate_id.")


@router.get("/passports/{qr_id}")
def get_public_passport(qr_id: str, db: Session = Depends(get_db)):
    """Publicly readable, strictly redacted E-Waste Digital Passport.
    NEVER exposes customer address, phone number, email, coordinates, or sensitive handover metadata.
    """
    item = db.query(Item).filter(Item.qr_id == qr_id.strip().upper()).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-Waste Passport QR ID not found.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
    history = (
        db.query(PickupStatusHistory)
        .filter(PickupStatusHistory.pickup_request_id == item.pickup_request_id)
        .order_by(PickupStatusHistory.created_at.asc())
        .all()
    )

    recycler_summary = None
    if pickup and pickup.assigned_recycler_id:
        rec = db.query(RecyclerProfile).filter(RecyclerProfile.id == pickup.assigned_recycler_id).first()
        if rec:
            recycler_summary = {
                "facility_name": rec.facility_name,
                "city": rec.service_city,
                "is_authorized": rec.is_authorized,
            }

    verified_cert = (
        db.query(Certificate)
        .filter(Certificate.item_id == item.id, Certificate.status == "verified")
        .first()
    )
    pending_cert = (
        db.query(Certificate)
        .filter(Certificate.item_id == item.id, Certificate.status != "verified")
        .first()
    )

    return {
        "qr_id": item.qr_id,
        "request_code": pickup.request_code if pickup else None,
        "item_name": item.item_name,
        "category": item.category,
        "quantity": item.quantity,
        "current_status": item.passport_status,
        "city": pickup.city if pickup else None,
        "actual_weight_kg": item.actual_weight_kg,
        "weight_verified": item.weight_verified,
        "received_quantity": item.received_quantity,
        "received_at": item.received_at,
        "processed_at": item.processed_at,
        "processing_notes": item.processing_notes,
        "recycler": recycler_summary,
        "certificate_status": (
            "verified" if verified_cert else (pending_cert.status if pending_cert else "not_uploaded")
        ),
        "verified_certificate": {
            "certificate_number": verified_cert.certificate_number,
            "processing_method": verified_cert.processing_method,
            "verified_at": verified_cert.verified_at,
        }
        if verified_cert
        else None,
        "timeline": [
            {
                "status": h.to_status,
                "timestamp": h.created_at,
                "note": h.reason,
            }
            for h in history
        ],
        "qr_data_url": generate_qr_data_url(item.qr_id),
        "privacy_notice": "Personal customer address, phone, email, and exact coordinates are redacted from public passports.",
    }
