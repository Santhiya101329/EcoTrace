"""Authentication, profile, and notification endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import CollectorProfile, Notification, RecyclerProfile, User
from app.repositories.audit_repo import record_audit_log
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(tags=["Auth & Profiles"])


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

    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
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
                service_city=payload.service_city or "Chennai",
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
        details={"role": assigned_role, "is_approved": is_approved},
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role, email=user.email)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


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
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.get("/profiles/me", response_model=UserResponse)
def get_profile_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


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
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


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
