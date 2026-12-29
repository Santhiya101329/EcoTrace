"""Email OTP delivery service (SMTP or Resend API).
SECURITY:
- Credentials are read strictly from backend environment variables.
- Never log plaintext OTPs or email passwords/API keys.
- Never falsely claim an OTP email was sent if provider configuration is missing or delivery fails.
"""
from email.message import EmailMessage
import logging
import smtplib
import ssl
from typing import Optional, Tuple

import httpx
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger("ecotrace.email")


def mask_email(email: Optional[str]) -> str:
    """Return a privacy-safe masked email address for collector UI feedback."""
    raw = (email or "").strip()
    if "@" not in raw:
        return "***"
    local, domain = raw.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[0]}{'*' * min(4, len(local) - 2)}{local[-1]}"
    return f"{masked_local}@{domain}"


def _clean(value: Optional[str]) -> str:
    return (value or "").strip().strip('"').strip("'")


def get_configured_email_provider() -> Optional[str]:
    if _clean(settings.resend_api_key):
        return "resend"
    if _clean(settings.smtp_host) and _clean(settings.smtp_username) and _clean(settings.smtp_password):
        return "smtp"
    return None


def is_email_configured() -> bool:
    return get_configured_email_provider() is not None


def _build_otp_message(
    *,
    to_email: str,
    customer_name: str,
    request_code: str,
    item_name: str,
    otp_code: str,
    expires_minutes: int,
) -> Tuple[str, str, str]:
    subject = f"EcoTrace Handover OTP for Pickup {request_code}"
    text_body = (
        f"Hello {customer_name or 'Customer'},\n\n"
        f"Your assigned EcoTrace collector has requested handover verification for your pickup:\n"
        f"- Request Code: {request_code}\n"
        f"- Item: {item_name}\n\n"
        f"Your 6-digit Handover OTP is: {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes. "
        f"Share this OTP with the collector only during physical handover.\n\n"
        f"If you did not expect a collector at this time, do not share the code and contact EcoTrace support.\n"
        f"— EcoTrace Smart E-Waste Collection Platform"
    )
    html_body = (
        f"<div style=\"font-family:Arial,sans-serif;max-width:520px;margin:0 auto;color:#0B2E22;\">"
        f"<h2 style=\"color:#0F7A4F;\">EcoTrace Handover Verification</h2>"
        f"<p>Hello {customer_name or 'Customer'},</p>"
        f"<p>Your assigned EcoTrace collector is ready to verify handover for pickup "
        f"<strong>{request_code}</strong> ({item_name}).</p>"
        f"<div style=\"background:#E5F7ED;border:1px solid #B7E4CC;border-radius:12px;"
        f"padding:18px;text-align:center;margin:20px 0;\">"
        f"<div style=\"font-size:12px;color:#56685F;text-transform:uppercase;letter-spacing:1px;\">"
        f"6-Digit Handover OTP</div>"
        f"<div style=\"font-size:32px;font-weight:800;letter-spacing:6px;margin-top:6px;\">{otp_code}</div>"
        f"</div>"
        f"<p style=\"font-size:13px;color:#56685F;\">Valid for {expires_minutes} minutes. "
        f"Share this code with your collector only during physical device handover.</p>"
        f"</div>"
    )
    return subject, text_body, html_body


def send_otp_email(
    *,
    to_email: str,
    customer_name: str,
    request_code: str,
    item_name: str,
    otp_code: str,
    expires_minutes: int,
) -> Tuple[str, str]:
    """Delivers the OTP email through the configured provider or raises a clear HTTP error."""
    provider = get_configured_email_provider()
    if not provider:
        logger.warning("Email OTP send blocked for %s: email delivery provider not configured.", request_code)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Email OTP delivery is not configured on this server. "
                "Configure SMTP (SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL) "
                "or RESEND_API_KEY in backend environment variables."
            ),
        )

    subject, text_body, html_body = _build_otp_message(
        to_email=to_email,
        customer_name=customer_name,
        request_code=request_code,
        item_name=item_name,
        otp_code=otp_code,
        expires_minutes=expires_minutes,
    )
    masked = mask_email(to_email)

    if provider == "resend":
        api_key = _clean(settings.resend_api_key)
        sender = _clean(settings.email_from) or _clean(settings.smtp_from_email) or "EcoTrace <onboarding@resend.dev>"
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "from": sender,
                        "to": [to_email],
                        "subject": subject,
                        "text": text_body,
                        "html": html_body,
                    },
                )
            if resp.status_code >= 400:
                logger.warning("Resend email delivery failed for %s with HTTP %s.", request_code, resp.status_code)
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Email provider rejected OTP delivery (HTTP {resp.status_code}). Check EMAIL_FROM / RESEND_API_KEY configuration.",
                )
            logger.info("Handover OTP email sent via Resend for %s to %s.", request_code, masked)
            return "resend", masked
        except HTTPException:
            raise
        except httpx.RequestError as exc:
            logger.warning("Resend network error for %s: %s", request_code, type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to reach email delivery service. Please retry in a moment.",
            )

    # SMTP provider
    host = _clean(settings.smtp_host)
    port = int(settings.smtp_port or 587)
    username = _clean(settings.smtp_username)
    password = _clean(settings.smtp_password)
    sender = _clean(settings.smtp_from_email) or _clean(settings.email_from) or username

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        context = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
                server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                if settings.smtp_use_tls:
                    server.starttls(context=context)
                server.login(username, password)
                server.send_message(msg)
        logger.info("Handover OTP email sent via SMTP for %s to %s.", request_code, masked)
        return "smtp", masked
    except smtplib.SMTPAuthenticationError:
        logger.warning("SMTP authentication failed when sending OTP for %s.", request_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="SMTP email authentication failed. Verify SMTP_USERNAME and SMTP_PASSWORD (or App Password) on the backend.",
        )
    except Exception as exc:
        logger.warning("SMTP email delivery failed for %s: %s", request_code, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to deliver OTP email via configured SMTP server. Check SMTP host, port, and network connectivity.",
        )
