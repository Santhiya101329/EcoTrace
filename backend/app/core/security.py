
"""Password hashing, JWT issuance/verification (local HS256 & Supabase JWT)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx
from jose import JWTError, jwk, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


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

    # 3. Verify Supabase ES256 tokens using the public JWKS
    try:
        header = jwt.get_unverified_header(token)

        if header.get("alg") != "ES256" or not header.get("kid"):
            return None

        jwks_url = (
            settings.supabase_url.rstrip("/")
            + "/auth/v1/.well-known/jwks.json"
        )

        response = httpx.get(jwks_url, timeout=5.0)
        response.raise_for_status()

        keys = response.json().get("keys", [])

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
            return None

        public_key = jwk.construct(signing_key, algorithm="ES256")

        payload = jwt.decode(
            token,
            public_key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=settings.supabase_url.rstrip("/") + "/auth/v1",
        )

        payload["_provider"] = "supabase"
        return payload

    except (JWTError, httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
