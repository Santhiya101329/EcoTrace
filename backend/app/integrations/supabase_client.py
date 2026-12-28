"""Supabase REST Storage helper for the PRIVATE 'ecotrace-uploads' bucket.
Never exposes private objects via /object/public/. Always issues short-lived signed URLs
after server-side ownership and role verification.
"""
import logging
from typing import Optional
import httpx

from app.core.config import settings

logger = logging.getLogger("ecotrace.storage")


def is_supabase_configured() -> bool:
    return bool(
        settings.supabase_url
        and settings.supabase_service_role_key
        and "YOUR_PROJECT_REF" not in settings.supabase_url
    )


async def upload_to_supabase_storage(
    content: bytes,
    object_path: str,
    content_type: str,
) -> Optional[str]:
    """Uploads bytes to the private Supabase bucket and returns canonical storage:// URI."""
    if not is_supabase_configured():
        return None
    bucket = settings.supabase_storage_bucket
    clean_path = object_path.lstrip("/")
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{clean_path}"
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, content=content)
        if resp.status_code < 300:
            return f"storage://{bucket}/{clean_path}"
        logger.warning("Supabase Storage upload failed with status %s", resp.status_code)
        return None
    except httpx.RequestError as exc:
        logger.warning("Supabase Storage upload network error: %s", exc)
        return None


async def create_supabase_signed_url(
    object_path: str,
    expires_in: int = 3600,
) -> Optional[str]:
    """Generates a time-limited signed URL for a private Supabase Storage object."""
    if not is_supabase_configured():
        return None
    bucket = settings.supabase_storage_bucket
    clean_path = object_path.lstrip("/")
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/sign/{bucket}/{clean_path}"
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=headers, json={"expiresIn": expires_in})
        if resp.status_code < 300:
            data = resp.json()
            signed_path = data.get("signedURL") or data.get("signedUrl")
            if signed_path:
                if signed_path.startswith("http"):
                    return signed_path
                prefix = "/storage/v1" if not signed_path.startswith("/storage/v1") else ""
                return f"{settings.supabase_url.rstrip('/')}{prefix}{signed_path}"
        logger.warning("Supabase create_signed_url failed with status %s", resp.status_code)
        return None
    except httpx.RequestError as exc:
        logger.warning("Supabase create_signed_url network error: %s", exc)
        return None
