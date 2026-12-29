"""Validated file upload storage (Private Supabase Storage with signed URLs, local fallback offline)."""
import secrets
from pathlib import Path
from typing import Optional, Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.integrations.supabase_client import (
    create_supabase_signed_url,
    is_supabase_configured,
    upload_to_supabase_storage,
)
from app.utils.image_hash import (
    ALLOWED_CERT_SIGNATURES,
    ALLOWED_IMAGE_SIGNATURES,
    validate_magic_bytes,
)

SAFE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


async def validate_and_read_upload(
    file: UploadFile,
    *,
    allow_pdf: bool = False,
) -> Tuple[bytes, str]:
    allowed_map = ALLOWED_CERT_SIGNATURES if allow_pdf else ALLOWED_IMAGE_SIGNATURES
    content_type = (file.content_type or "").lower()
    if content_type not in allowed_map:
        allowed_list = ", ".join(allowed_map.keys())
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{content_type}'. Allowed: {allowed_list}.",
        )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {settings.max_upload_size_mb} MB.",
        )

    if not validate_magic_bytes(content, content_type, allowed_map):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match its declared MIME type.",
        )

    return content, content_type


def save_local_file(content: bytes, content_type: str, folder: str = "items") -> Tuple[str, str]:
    safe_folder = folder if folder in ("items", "certs", "evidence") else "items"
    ext = SAFE_EXTENSIONS.get(content_type, ".bin")
    filename = f"{secrets.token_hex(12)}{ext}"
    base_dir = Path(settings.local_upload_dir).resolve() / safe_folder
    base_dir.mkdir(parents=True, exist_ok=True)
    target = (base_dir / filename).resolve()
    if not str(target).startswith(str(base_dir)):
        raise HTTPException(status_code=400, detail="Invalid upload path.")
    with open(target, "wb") as f:
        f.write(content)
    return f"/uploads/{safe_folder}/{filename}", filename


def extract_supabase_object_path(stored_ref: Optional[str]) -> Optional[str]:
    if not stored_ref:
        return None
    bucket = settings.supabase_storage_bucket
    prefix = f"storage://{bucket}/"
    if stored_ref.startswith(prefix):
        return stored_ref[len(prefix):]
    if stored_ref.startswith(("items/", "certs/", "evidence/")):
        return stored_ref
    return None


async def resolve_authorized_file_url(
    stored_ref: Optional[str],
    expires_in: int = 3600,
) -> Optional[str]:
    """Resolves a stored storage:// reference into a short-lived signed URL after auth checks."""
    if not stored_ref:
        return None
    obj_path = extract_supabase_object_path(stored_ref)
    if obj_path:
        return await create_supabase_signed_url(obj_path, expires_in=expires_in)
    return stored_ref


async def save_upload_file(
    content: bytes,
    content_type: str,
    folder: str = "items",
) -> Tuple[str, str]:
    """Uploads to private Supabase Storage when configured; falls back to local disk for offline dev."""
    safe_folder = folder if folder in ("items", "certs", "evidence") else "items"
    ext = SAFE_EXTENSIONS.get(content_type, ".bin")
    filename = f"{secrets.token_hex(12)}{ext}"

    if is_supabase_configured():
        object_path = f"{safe_folder}/{filename}"
        stored_ref = await upload_to_supabase_storage(content, object_path, content_type)
        if stored_ref:
            return stored_ref, filename
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload file to private Supabase Storage bucket.",
        )

    return save_local_file(content, content_type, folder=safe_folder)
