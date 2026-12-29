"""Shared handover OTP status calculation, cooldown enforcement, and state serialization."""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.core.config import settings
from app.models.entities import Handover
from app.services.email_service import mask_email


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def compute_otp_state(
    handover: Optional[Handover],
    *,
    customer_email: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute honest OTP verification state without ever exposing plaintext OTPs."""
    masked = mask_email(customer_email) if customer_email else None
    max_attempts = handover.max_attempts if handover else settings.otp_max_attempts
    attempts = handover.otp_attempts if handover else 0
    attempts_remaining = max(0, max_attempts - attempts)

    if not handover or not handover.otp_hash or handover.otp_hash == "PENDING_GENERATION":
        return {
            "otp_status": "not_sent",
            "otp_verified": False,
            "otp_attempts": 0,
            "max_attempts": max_attempts,
            "attempts_remaining": max_attempts,
            "otp_expires_at": None,
            "otp_verified_at": None,
            "resend_cooldown_remaining": 0,
            "customer_email_masked": masked,
        }

    expires_at = ensure_utc(handover.otp_expires_at)
    now = datetime.now(timezone.utc)

    if handover.otp_verified:
        return {
            "otp_status": "verified",
            "otp_verified": True,
            "otp_attempts": attempts,
            "max_attempts": max_attempts,
            "attempts_remaining": attempts_remaining,
            "otp_expires_at": expires_at.isoformat() if expires_at else None,
            "otp_verified_at": handover.otp_verified_at.isoformat() if handover.otp_verified_at else None,
            "resend_cooldown_remaining": 0,
            "customer_email_masked": masked,
        }

    cooldown_remaining = 0
    if expires_at is not None:
        issued_at = expires_at - timedelta(minutes=settings.otp_expire_minutes)
        cooldown_until = issued_at + timedelta(seconds=settings.otp_resend_cooldown_seconds)
        if issued_at <= now < cooldown_until:
            cooldown_remaining = max(1, int((cooldown_until - now).total_seconds()))

    if expires_at is not None and now > expires_at:
        otp_status = "expired"
    elif attempts >= max_attempts:
        otp_status = "locked"
    else:
        otp_status = "sent"

    return {
        "otp_status": otp_status,
        "otp_verified": False,
        "otp_attempts": attempts,
        "max_attempts": max_attempts,
        "attempts_remaining": attempts_remaining,
        "otp_expires_at": expires_at.isoformat() if expires_at else None,
        "otp_verified_at": None,
        "resend_cooldown_remaining": cooldown_remaining,
        "customer_email_masked": masked,
    }
