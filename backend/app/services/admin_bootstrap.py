"""Secure, concurrency-safe, one-time first Admin bootstrap service.

Strict guarantees:
1. Serializes concurrent bootstrap attempts via PostgreSQL transaction advisory
   lock (`pg_advisory_xact_lock`) and process-wide thread lock for SQLite.
2. Refuses execution if ANY existing user has role == 'admin'.
3. Refuses to convert or modify any existing Customer/Collector/Recycler user.
4. Hashes password using app.core.security.hash_password (bcrypt).
5. Writes an audit_logs entry documenting initial system bootstrap.
"""
import threading
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.entities import User
from app.repositories.audit_repo import record_audit_log

_BOOTSTRAP_THREAD_LOCK = threading.Lock()
_POSTGRES_ADVISORY_LOCK_KEY = 783451029


def _acquire_bootstrap_lock(db: Session) -> None:
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": _POSTGRES_ADVISORY_LOCK_KEY},
        )


def bootstrap_first_admin(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    phone: Optional[str] = None,
    city: Optional[str] = None,
    source: str = "bootstrap",
    ip_address: Optional[str] = None,
) -> User:
    """Provision the initial Admin user exactly once without touching existing users."""
    with _BOOTSTRAP_THREAD_LOCK:
        _acquire_bootstrap_lock(db)

        existing_admin = db.query(User).filter(User.role == "admin").first()
        if existing_admin:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Initial Admin account already exists. One-time bootstrap cannot be repeated.",
            )

        email_norm = email.strip().lower()
        existing_user = db.query(User).filter(User.email == email_norm).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists and will not be converted or modified.",
            )

        admin_user = User(
            email=email_norm,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            phone=phone.strip() if phone and phone.strip() else None,
            city=city.strip() if city and city.strip() else None,
            role="admin",
            is_active=True,
            is_approved=True,
            preferred_language="en",
        )
        db.add(admin_user)
        db.flush()

        record_audit_log(
            db,
            actor_id=admin_user.id,
            actor_role="system",
            action="first_admin_bootstrapped",
            entity_type="user",
            entity_id=admin_user.id,
            details={
                "source": source,
                "role": "admin",
                "note": "Initial Admin provisioned with no pre-existing Admin actor.",
            },
            ip_address=ip_address,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Unable to provision initial Admin due to a conflicting user record.",
            ) from exc

        db.refresh(admin_user)
        return admin_user
