"""Cryptographic utilities for OTPs, request codes, and QR passport IDs."""
import hashlib
import hmac
import secrets


def generate_otp(length: int = 6) -> str:
    """Cryptographically secure numeric OTP."""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_otp(otp: str, salt: str) -> str:
    """SHA-256 hash of OTP salted with pickup/handover context."""
    return hashlib.sha256(f"{salt}:{otp}".encode("utf-8")).hexdigest()


def verify_otp_hash(otp: str, salt: str, expected_hash: str) -> bool:
    computed = hash_otp(otp, salt)
    return hmac.compare_digest(computed, expected_hash)


def generate_request_code() -> str:
    return f"ECO-{secrets.token_hex(3).upper()}"


def generate_qr_id() -> str:
    return f"ETP-{secrets.token_urlsafe(8).replace('-', '').replace('_', '').upper()[:12]}"


def generate_group_code() -> str:
    return f"GRP-{secrets.token_hex(3).upper()}"


def generate_certificate_number() -> str:
    return f"CERT-{secrets.token_hex(4).upper()}"
