"""Image validation, OTP handover verification, and redacted public QR passport routes."""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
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
from app.repositories.audit_repo import record_audit_log
from app.schemas.operations import OtpVerifyRequest
from app.services.image_verification import verify_item_image
from app.services.qr_service import generate_qr_data_url
from app.services.storage_service import (
    resolve_authorized_file_url,
    save_upload_file,
    validate_and_read_upload,
)
from app.utils.crypto import generate_otp, hash_otp, verify_otp_hash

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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Issues a short-lived signed URL ONLY after verifying role + resource ownership."""
    if pickup_id:
        pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
        if not pickup or not pickup.photo_url:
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
        signed = await resolve_authorized_file_url(pickup.photo_url, expires_in=900)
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


@router.post("/handovers/{handover_id}/generate-otp")
def generate_handover_otp(
    handover_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"otp_gen:{current_user.id}", max_requests=10, window_seconds=60)

    # Allow lookup by either handover.id or pickup_request_id for convenience
    handover = (
        db.query(Handover)
        .filter((Handover.id == handover_id) | (Handover.pickup_request_id == handover_id))
        .first()
    )
    if not handover:
        raise HTTPException(
            status_code=404,
            detail="Handover record not found. Collector must verify GPS arrival first.",
        )
    pickup = db.query(PickupRequest).filter(PickupRequest.id == handover.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    assignment = db.query(Assignment).filter(Assignment.id == handover.assignment_id).first()
    is_owner = current_user.id == pickup.customer_id
    is_collector = assignment and current_user.id == assignment.collector_id
    if not (is_owner or is_collector or current_user.role == "admin"):
        raise HTTPException(status_code=403, detail="Not authorized to generate OTP for this handover.")

    if not handover.gps_verified:
        raise HTTPException(status_code=400, detail="Collector GPS arrival must be verified before OTP generation.")
    if handover.otp_verified:
        raise HTTPException(status_code=409, detail="OTP has already been verified and cannot be reused.")

    otp_code = generate_otp(6)
    handover.otp_hash = hash_otp(otp_code, salt=handover.id)
    handover.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.otp_expire_minutes)
    handover.otp_attempts = 0
    handover.max_attempts = settings.otp_max_attempts

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="handover_otp_generated",
        entity_type="handover",
        entity_id=handover.id,
        # Never log raw OTP!
        details={"expires_in_minutes": settings.otp_expire_minutes},
    )
    db.commit()

    # In production with Supabase/SMS, send directly to the customer.
    # Only the owning customer (not the collector) receives the OTP in the API response.
    return {
        "handover_id": handover.id,
        "expires_at": handover.otp_expires_at,
        "otp": otp_code if is_owner else None,
        "delivery_note": (
            "Share this OTP with the collector only after physical handover."
            if is_owner
            else "OTP generated securely for the customer. Ask the customer for the 6-digit code."
        ),
    }


@router.post("/handovers/{handover_id}/verify-otp")
def verify_handover_otp(
    handover_id: str,
    payload: OtpVerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"otp_verify:{current_user.id}:{client_ip}", max_requests=10, window_seconds=60)

    handover = (
        db.query(Handover)
        .filter((Handover.id == handover_id) | (Handover.pickup_request_id == handover_id))
        .first()
    )
    if not handover:
        raise HTTPException(status_code=404, detail="Handover not found.")

    assignment = db.query(Assignment).filter(Assignment.id == handover.assignment_id).first()
    if current_user.role != "admin" and (not assignment or assignment.collector_id != current_user.id):
        raise HTTPException(status_code=403, detail="Only the assigned collector may verify handover OTP.")

    if not handover.gps_verified:
        raise HTTPException(status_code=400, detail="GPS geofence arrival must be verified first.")
    if handover.otp_verified:
        raise HTTPException(status_code=409, detail="OTP already used and cannot be reused.")
    if handover.otp_attempts >= handover.max_attempts:
        raise HTTPException(status_code=429, detail="Maximum OTP verification attempts exceeded.")

    now = datetime.now(timezone.utc)
    expires_at = handover.otp_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if now > expires_at:
        raise HTTPException(status_code=400, detail="OTP has expired. Request a new OTP.")

    handover.otp_attempts += 1
    if not verify_otp_hash(payload.otp, salt=handover.id, expected_hash=handover.otp_hash):
        record_audit_log(
            db,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="handover_otp_failed",
            entity_type="handover",
            entity_id=handover.id,
            details={"attempts": handover.otp_attempts},
        )
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP code.")

    handover.otp_verified = True
    handover.otp_verified_at = now
    handover.customer_confirmed = payload.customer_confirmed

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="handover_otp_verified",
        entity_type="handover",
        entity_id=handover.id,
        details={"gps_verified": True},
    )
    db.commit()
    return {"handover_id": handover.id, "otp_verified": True, "gps_verified": handover.gps_verified}


@router.get("/passports/{qr_id}")
def get_public_passport(qr_id: str, db: Session = Depends(get_db)):
    """Publicly readable, strictly redacted E-Waste Digital Passport.
    NEVER exposes customer address, phone number, email, coordinates, or OTPs.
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
