
"""Password hashing, JWT issuance/verification (local HS256 & Supabase JWT)."""

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from jose import JWTError, jwk, jwt
from passlib.context import CryptContext

from app.core.config import settings

logger = logging.getLogger("ecotrace.security")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
_jwks_cache: Dict[str, Any] = {"url": "", "expires_at": 0.0, "keys": []}


def _get_supabase_jwks_keys(force_refresh: bool = False) -> List[Dict[str, Any]]:
    base_url = (settings.supabase_url or "").strip().rstrip("/")
    if not base_url or "YOUR_PROJECT_REF" in base_url:
        return []
    jwks_url = f"{base_url}/auth/v1/.well-known/jwks.json"
    now = time.monotonic()
    if (
        not force_refresh
        and _jwks_cache["url"] == jwks_url
        and _jwks_cache["expires_at"] > now
        and _jwks_cache["keys"]
    ):
        return _jwks_cache["keys"]
    response = httpx.get(jwks_url, timeout=5.0)
    response.raise_for_status()
    keys = response.json().get("keys", [])
    _jwks_cache["url"] = jwks_url
    _jwks_cache["expires_at"] = now + 300.0
    _jwks_cache["keys"] = keys
    return keys


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    subject: str,
    role: str,
    email: str,
    expires_minutes: Optional[int] = None,
) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "email": email,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "iss": "ecotrace-api",
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify local EcoTrace JWTs and Supabase JWTs."""

    # 1. Verify local EcoTrace JWT (HS256)
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"verify_aud": False},
        )
    except JWTError:
        pass

    # 2. Verify legacy Supabase HS256 tokens, if configured
    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            payload["_provider"] = "supabase"
            return payload
        except JWTError:
            pass

    # 3. Verify Supabase ES256 tokens using cached public JWKS (refresh once on unseen kid)
    try:
        header = jwt.get_unverified_header(token)

        if header.get("alg") != "ES256" or not header.get("kid"):
            logger.warning("Token verification failed: unsupported alg=%s", header.get("alg"))
            return None

        base_url = (settings.supabase_url or "").strip().rstrip("/")
        if not base_url or "YOUR_PROJECT_REF" in base_url:
            logger.warning("Supabase ES256 token rejected because SUPABASE_URL is not configured.")
            return None

        keys = _get_supabase_jwks_keys()
        signing_key = next(
            (
                key for key in keys
                if key.get("kid") == header["kid"]
                and key.get("kty") == "EC"
                and key.get("alg") == "ES256"
            ),
            None,
        )

        if not signing_key:
            keys = _get_supabase_jwks_keys(force_refresh=True)
            signing_key = next(
                (
                    key for key in keys
                    if key.get("kid") == header["kid"]
                    and key.get("kty") == "EC"
                    and key.get("alg") == "ES256"
                ),
                None,
            )

        if not signing_key:
            logger.warning("Supabase JWKS signing key not found for token kid.")
            return None

        public_key = jwk.construct(signing_key, algorithm="ES256")

        payload = jwt.decode(
            token,
            public_key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=base_url + "/auth/v1",
        )

        payload["_provider"] = "supabase"
        return payload

    except (JWTError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Supabase ES256 token verification failed (%s).", type(exc).__name__)
        return None
