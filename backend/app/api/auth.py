"""Authentication, profile, and notification endpoints."""
import hmac
import logging
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import CollectorProfile, Notification, RecyclerProfile, User
from app.repositories.audit_repo import record_audit_log
from app.schemas.auth import (
    AdminBootstrapRequest,
    AuthTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.admin_bootstrap import bootstrap_first_admin

router = APIRouter(tags=["Auth & Profiles"])
logger = logging.getLogger("ecotrace.auth")


def normalize_bootstrap_token(raw: Optional[str]) -> str:
    """Normalize a bootstrap token by trimming whitespace, outer quotes, and Bearer prefix."""
    value = (raw or "").strip()
    while len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        value = value[1:-1].strip()
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
        while len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1].strip()
    return value


def _serialize_user(user: User) -> UserResponse:
    city = user.city
    if not city and user.collector_profile:
        city = user.collector_profile.service_city
    elif not city and user.recycler_profile:
        city = user.recycler_profile.service_city
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        city=city,
        role=user.role,
        is_active=user.is_active,
        is_approved=user.is_approved,
        preferred_language=user.preferred_language,
        created_at=user.created_at,
    )


@router.post("/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"register:{client_ip}", max_requests=20, window_seconds=60)

    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")

    # Never allow self-registration as admin or authorized recycler.
    # Collector applications require admin approval (is_approved=False).
    assigned_role = payload.requested_role
    is_approved = assigned_role == "customer"
    resolved_city = (payload.city or payload.service_city or "").strip() or None

    if assigned_role == "collector" and (not resolved_city or len(resolved_city) < 2):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please enter your service city (at least 2 characters).",
        )

    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone and payload.phone.strip() else None,
        city=resolved_city,
        role=assigned_role,
        is_active=True,
        is_approved=is_approved,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    if assigned_role == "collector":
        db.add(
            CollectorProfile(
                user_id=user.id,
                service_city=resolved_city,
                is_available=True,
                active_workload=0,
                max_capacity=8,
            )
        )

    record_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="user_registered",
        entity_type="user",
        entity_id=user.id,
        details={"role": assigned_role, "is_approved": is_approved, "city": resolved_city},
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role, email=user.email)
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.post("/auth/bootstrap-admin", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_admin_endpoint(
    payload: AdminBootstrapRequest,
    request: Request,
    x_bootstrap_token: Optional[str] = Header(default=None, alias="X-Bootstrap-Token"),
    db: Session = Depends(get_db),
):
    """One-time, token-gated endpoint to provision the initial Admin account.

    Disabled completely unless ADMIN_BOOTSTRAP_TOKEN (>=24 chars) is configured in
    backend environment variables, and permanently refused once any Admin exists.
    """
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"bootstrap_admin:{client_ip}", max_requests=10, window_seconds=60)

    expected_token = normalize_bootstrap_token(settings.admin_bootstrap_token)
    if len(expected_token) < 24:
        logger.warning(
            "bootstrap-admin 403: server bootstrap token %s (length=%d, required>=24).",
            "unconfigured" if len(expected_token) == 0 else "too_short",
            len(expected_token),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="One-time Admin bootstrap is not enabled on this server.",
        )

    provided_token = normalize_bootstrap_token(x_bootstrap_token)
    if not provided_token:
        logger.warning("bootstrap-admin 403: X-Bootstrap-Token header missing or empty.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing bootstrap token.",
        )
    if not hmac.compare_digest(provided_token, expected_token):
        logger.warning(
            "bootstrap-admin 403: bootstrap token mismatch (expected_len=%d, provided_len=%d).",
            len(expected_token),
            len(provided_token),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing bootstrap token.",
        )

    admin_user = bootstrap_first_admin(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        phone=payload.phone,
        city=payload.city,
        source="bootstrap_endpoint",
        ip_address=client_ip,
    )
    token = create_access_token(subject=admin_user.id, role=admin_user.role, email=admin_user.email)
    return AuthTokenResponse(access_token=token, user=_serialize_user(admin_user))


@router.post("/auth/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"login:{client_ip}", max_requests=30, window_seconds=60)

    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash or ""):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    token = create_access_token(subject=user.id, role=user.role, email=user.email)
    return AuthTokenResponse(access_token=token, user=_serialize_user(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.get("/profiles/me", response_model=UserResponse)
def get_profile_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.patch("/profiles/me", response_model=UserResponse)
def update_profile_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip()
    if payload.city is not None:
        cleaned_city = payload.city.strip()
        current_user.city = cleaned_city
        if current_user.collector_profile:
            current_user.collector_profile.service_city = cleaned_city
        if current_user.recycler_profile:
            current_user.recycler_profile.service_city = cleaned_city
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user)


@router.get("/notifications")
def list_my_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notes = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "body": n.body,
            "notification_type": n.notification_type,
            "delivery_status": n.delivery_status,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in notes
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Notification not found.")
    note.is_read = True
    note.delivery_status = "delivered"
    db.commit()
    return {"id": note.id, "is_read": True}
