"""Perceptual image hashing (dHash) and file magic-byte validation."""
import hashlib
import io
from typing import Optional

ALLOWED_IMAGE_SIGNATURES = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/webp": [b"RIFF"],
}

ALLOWED_CERT_SIGNATURES = {
    "application/pdf": [b"%PDF-"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
}


def validate_magic_bytes(content: bytes, content_type: str, allowed_map: dict) -> bool:
    signatures = allowed_map.get(content_type)
    if not signatures:
        return False
    if content_type == "image/webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return any(content.startswith(sig) for sig in signatures)


def compute_perceptual_hash(image_bytes: bytes) -> str:
    """
    Computes a 64-bit difference hash (dHash) using Pillow when available.
    Falls back to SHA-256 prefix if image bytes cannot be decoded by Pillow.
    """
    try:
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as img:
            gray = img.convert("L").resize((9, 8))
            pixels = list(gray.getdata())
            diff_bits = 0
            for row in range(8):
                for col in range(8):
                    left = pixels[row * 9 + col]
                    right = pixels[row * 9 + col + 1]
                    diff_bits = (diff_bits << 1) | (1 if left > right else 0)
            return f"dhash:{diff_bits:016x}"
    except Exception:
        return f"sha256:{hashlib.sha256(image_bytes).hexdigest()[:16]}"


def hamming_distance(hash_a: Optional[str], hash_b: Optional[str]) -> Optional[int]:
    if not hash_a or not hash_b:
        return None
    if hash_a == hash_b:
        return 0
    if hash_a.startswith("dhash:") and hash_b.startswith("dhash:"):
        try:
            a = int(hash_a.split(":", 1)[1], 16)
            b = int(hash_b.split(":", 1)[1], 16)
            return (a ^ b).bit_count()
        except ValueError:
            return None
    return None
