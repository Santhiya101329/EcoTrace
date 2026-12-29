"""Authentication & RBAC FastAPI dependencies.
Never trusts a role supplied by the frontend — always loads authoritative user row from DB.
Auto-provisions a least-privilege 'customer' profile on first valid Supabase Auth sign-in.
"""
from typing import Callable, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rls import apply_rls_context
from app.core.security import decode_access_token
from app.models.entities import User
from app.repositories.audit_repo import record_audit_log

bearer_scheme = HTTPBearer(auto_error=False)


def _provision_supabase_customer(db: Session, sub: str, payload: dict) -> Optional[User]:
    email = (payload.get("email") or "").strip().lower()
    if not email:
        return None
    meta = payload.get("user_metadata") or {}
    full_name = (
        meta.get("full_name")
        or meta.get("name")
        or email.split("@")[0]
    ).strip()[:160]
    city = (meta.get("city") or meta.get("service_city") or "").strip()[:100] or None
    phone = (meta.get("phone") or "").strip()[:30] or None

    # NEVER trust any role stored in Supabase user_metadata supplied during signup.
    # New OAuth / email users always start as least-privilege 'customer'.
    user = User(
        auth_user_id=sub,
        email=email,
        full_name=full_name or "EcoTrace User",
        phone=phone,
        city=city,
        role="customer",
        is_active=True,
        is_approved=True,
        preferred_language="en",
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        actor_id=user.id,
        actor_role="customer",
        action="supabase_user_provisioned",
        entity_type="user",
        entity_id=user.id,
        details={"auth_provider": "supabase"},
    )
    try:
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        return db.query(User).filter(User.auth_user_id == sub).first()


def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not credentials or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    if not payload:
        return None

    sub = payload.get("sub")
    if not sub:
        return None

    if payload.get("_provider") == "supabase":
        user = db.query(User).filter(User.auth_user_id == sub).first()
        if not user and payload.get("email"):
            email_norm = payload["email"].strip().lower()
            user = db.query(User).filter(User.email == email_norm).first()
            if user and not user.auth_user_id:
                user.auth_user_id = sub
                db.commit()
                db.refresh(user)
        if not user:
            user = _provision_supabase_customer(db, sub, payload)
        if not user or not user.is_active:
            return None
        apply_rls_context(db, str(user.id), user.role)
        return user

    user = db.query(User).filter(User.id == sub).first()
    if not user or not user.is_active:
        return None
    apply_rls_context(db, str(user.id), user.role)
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required.",
        )
    user = get_current_user_optional(credentials=credentials, db=db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not authorized for this action.",
            )
        # Privileged operational roles require explicit Admin approval before acting
        if not current_user.is_approved and current_user.role in ("admin", "recycler", "collector"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is pending administrative approval.",
            )
        return current_user

    return _guard
