"""Image validation, collector-initiated Email OTP handover verification, and redacted public QR passport routes."""
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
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
from app.services.email_service import mask_email, send_otp_email
from app.services.image_verification import verify_item_image
from app.services.notification_service import create_notification
from app.services.otp_service import compute_otp_state, ensure_utc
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


def _resolve_collector_otp_target(
    db: Session,
    target_id: str,
    current_user: User,
) -> Tuple[Optional[Handover], Assignment, PickupRequest, User]:
    """Resolve handover/assignment/pickup target and enforce strict assigned-collector ownership."""
    handover = (
        db.query(Handover)
        .filter(
            (Handover.id == target_id)
            | (Handover.pickup_request_id == target_id)
            | (Handover.assignment_id == target_id)
        )
        .first()
    )
    assignment: Optional[Assignment] = None
    if handover:
        assignment = (
            db.query(Assignment)
            .filter(Assignment.id == handover.assignment_id)
            .first()
        )
    if not assignment:
        assignment = (
            db.query(Assignment)
            .filter(
                ((Assignment.id == target_id) | (Assignment.pickup_request_id == target_id)),
                Assignment.is_active.is_(True),
            )
            .order_by(Assignment.created_at.desc())
            .first()
        )
    if not assignment:
        assignment = (
            db.query(Assignment)
            .filter((Assignment.id == target_id) | (Assignment.pickup_request_id == target_id))
            .order_by(Assignment.created_at.desc())
            .first()
        )
    if not assignment:
        raise HTTPException(
            status_code=404,
            detail="Active collector assignment not found for this pickup.",
        )

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    if current_user.role != "collector" or str(assignment.collector_id) != str(current_user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the authenticated collector assigned to this pickup can manage customer OTP verification.",
        )
    if not assignment.is_active or assignment.status in ("rejected", "cancelled", "completed", "timed_out"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot run OTP verification for assignment in status '{assignment.status}'.",
        )
    if not handover:
        handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
    customer = db.query(User).filter(User.id == pickup.customer_id).first()
    if not customer or not (customer.email or "").strip():
        raise HTTPException(
            status_code=400,
            detail="Customer does not have a registered email address for OTP delivery.",
        )
    return handover, assignment, pickup, customer


def _initiate_collector_email_otp(
    *,
    target_id: str,
    current_user: User,
    db: Session,
):
    rate_limiter.check(f"otp_gen:{current_user.id}:{target_id}", max_requests=6, window_seconds=300)
    handover, assignment, pickup, customer = _resolve_collector_otp_target(db, target_id, current_user)

    if handover and handover.otp_verified:
        raise HTTPException(status_code=409, detail="Customer OTP has already been verified and cannot be regenerated.")

    now = datetime.now(timezone.utc)
    if handover and handover.otp_hash and handover.otp_hash != "PENDING_GENERATION":
        state = compute_otp_state(handover, customer_email=customer.email)
        cooldown_left = state["resend_cooldown_remaining"]
        if cooldown_left > 0 and state["otp_status"] != "expired":
            raise HTTPException(
                status_code=429,
                detail=f"Please wait {cooldown_left}s before resending the verification OTP.",
                headers={"Retry-After": str(cooldown_left)},
            )

    if not handover:
        handover = Handover(
            pickup_request_id=pickup.id,
            assignment_id=assignment.id,
            otp_hash="PENDING_GENERATION",
            otp_expires_at=now,
            gps_verified=False,
        )
        db.add(handover)
        db.flush()
    else:
        handover.assignment_id = assignment.id

    otp_code = generate_otp(6)
    otp_expires_at = now + timedelta(minutes=settings.otp_expire_minutes)

    # Deliver via email BEFORE finalizing DB OTP hash; never report sent if delivery fails
    try:
        provider, masked_recipient = send_otp_email(
            to_email=customer.email.strip(),
            customer_name=customer.full_name,
            request_code=pickup.request_code,
            item_name=pickup.item_name,
            otp_code=otp_code,
            expires_minutes=settings.otp_expire_minutes,
        )
    except HTTPException:
        db.rollback()
        raise

    handover.otp_hash = hash_otp(otp_code, salt=str(handover.id))
    handover.otp_expires_at = otp_expires_at
    handover.otp_attempts = 0
    handover.max_attempts = settings.otp_max_attempts

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="handover_otp_sent",
        entity_type="handover",
        entity_id=handover.id,
        # Never log plaintext OTP!
        details={
            "pickup_request_id": str(pickup.id),
            "assignment_id": str(assignment.id),
            "delivery_channel": "email",
            "email_provider": provider,
            "recipient_masked": masked_recipient,
            "expires_in_minutes": settings.otp_expire_minutes,
        },
    )
    create_notification(
        db,
        user_id=customer.id,
        title=f"Handover OTP sent for {pickup.request_code}",
        body=(
            f"Your assigned collector has sent a 6-digit handover verification OTP to {masked_recipient}. "
            "Share this code with your collector only during physical handover."
        ),
        notification_type="handover_otp",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    db.commit()
    db.refresh(handover)

    otp_state = compute_otp_state(handover, customer_email=customer.email)
    return {
        "handover_id": handover.id,
        "assignment_id": assignment.id,
        "pickup_request_id": pickup.id,
        "otp_status": otp_state["otp_status"],
        "delivery_channel": "email",
        "email_provider": provider,
        "recipient_masked": masked_recipient,
        "expires_at": handover.otp_expires_at,
        "cooldown_seconds": settings.otp_resend_cooldown_seconds,
        "delivery_note": f"6-digit verification OTP sent to customer email ({masked_recipient}). Ask the customer for the code.",
    }


def _verify_collector_handover_otp(
    *,
    target_id: str,
    payload: OtpVerifyRequest,
    request: Request,
    current_user: User,
    db: Session,
):
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"otp_verify:{current_user.id}:{client_ip}", max_requests=15, window_seconds=60)

    handover, assignment, pickup, customer = _resolve_collector_otp_target(db, target_id, current_user)
    if not handover or not handover.otp_hash or handover.otp_hash == "PENDING_GENERATION":
        raise HTTPException(
            status_code=400,
            detail="No OTP has been sent yet. Click 'Send OTP' to email the customer first.",
        )

    if handover.otp_verified:
        raise HTTPException(status_code=409, detail="OTP has already been verified and cannot be reused.")
    if handover.otp_attempts >= handover.max_attempts:
        raise HTTPException(
            status_code=429,
            detail="Maximum OTP verification attempts exceeded. Wait for the cooldown and resend a new OTP.",
        )

    now = datetime.now(timezone.utc)
    expires_at = ensure_utc(handover.otp_expires_at)
    if expires_at is not None and now > expires_at:
        raise HTTPException(status_code=400, detail="OTP has expired. Click 'Resend OTP' to issue a new code.")

    handover.otp_attempts += 1
    if not verify_otp_hash(payload.otp, salt=str(handover.id), expected_hash=handover.otp_hash):
        remaining = max(0, handover.max_attempts - handover.otp_attempts)
        record_audit_log(
            db,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="handover_otp_failed",
            entity_type="handover",
            entity_id=handover.id,
            details={"pickup_request_id": str(pickup.id), "attempts": handover.otp_attempts, "remaining": remaining},
        )
        db.commit()
        if remaining == 0:
            raise HTTPException(
                status_code=429,
                detail="Invalid OTP code. Maximum attempts reached — please resend a new OTP.",
            )
        raise HTTPException(
            status_code=400,
            detail=f"Invalid OTP code. {remaining} attempt(s) remaining.",
        )

    handover.otp_verified = True
    handover.otp_verified_at = now
    handover.customer_confirmed = True
    handover.collector_confirmed = True

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="handover_otp_verified",
        entity_type="handover",
        entity_id=handover.id,
        details={
            "pickup_request_id": str(pickup.id),
            "assignment_id": str(assignment.id),
            "gps_verified": handover.gps_verified,
        },
    )
    create_notification(
        db,
        user_id=customer.id,
        title=f"Handover OTP verified for {pickup.request_code}",
        body="Your collector has verified the 6-digit handover OTP.",
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    db.commit()
    return {
        "handover_id": handover.id,
        "assignment_id": assignment.id,
        "pickup_request_id": pickup.id,
        "otp_verified": True,
        "otp_status": "verified",
        "gps_verified": handover.gps_verified,
        "recipient_masked": mask_email(customer.email),
    }


@router.post("/assignments/{assignment_id}/send-otp")
def collector_send_assignment_otp(
    assignment_id: str,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    """Collector-only endpoint to generate and email the 6-digit handover OTP to the customer."""
    return _initiate_collector_email_otp(target_id=assignment_id, current_user=current_user, db=db)


@router.post("/handovers/{handover_id}/generate-otp")
def generate_handover_otp(
    handover_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Collector-initiated OTP trigger (Customer/Admin/unassigned callers strictly rejected with 403)."""
    return _initiate_collector_email_otp(target_id=handover_id, current_user=current_user, db=db)


@router.post("/assignments/{assignment_id}/verify-otp")
def collector_verify_assignment_otp(
    assignment_id: str,
    payload: OtpVerifyRequest,
    request: Request,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    return _verify_collector_handover_otp(
        target_id=assignment_id,
        payload=payload,
        request=request,
        current_user=current_user,
        db=db,
    )


@router.post("/handovers/{handover_id}/verify-otp")
def verify_handover_otp(
    handover_id: str,
    payload: OtpVerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _verify_collector_handover_otp(
        target_id=handover_id,
        payload=payload,
        request=request,
        current_user=current_user,
        db=db,
    )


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
