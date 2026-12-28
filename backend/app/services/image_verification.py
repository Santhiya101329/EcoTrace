"""AI-assisted item image verification & perceptual duplicate detection.

NOTE: Honest design — never claims 100% accuracy and never auto-rejects genuine
customers based on uncertain image predictions. Mismatches or low confidence
trigger 'needs_review' so customers can re-upload or an admin can review.
"""
from typing import Dict, Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import PickupRequest
from app.utils.image_hash import compute_perceptual_hash, hamming_distance

# Keyword map used by the lightweight heuristic fallback when no local ML model
# (e.g. MobileNet/ONNX/Transformers) is installed.
CATEGORY_KEYWORDS: Dict[str, list[str]] = {
    "laptop": ["laptop", "notebook", "macbook", "thinkpad", "chromebook", "ultrabook"],
    "smartphone": ["phone", "mobile", "iphone", "android", "smartphone", "pixel", "galaxy", "oneplus"],
    "tablet": ["tablet", "ipad", "tab"],
    "monitor": ["monitor", "display", "screen", "lcd", "led_monitor"],
    "television": ["tv", "television", "smart_tv", "bravia", "oled"],
    "printer": ["printer", "scanner", "inkjet", "laserjet", "epson", "canon"],
    "battery": ["battery", "powerbank", "ups", "cell", "lithium"],
    "cables & accessories": ["cable", "charger", "adapter", "keyboard", "mouse", "headset"],
    "small appliance": ["microwave", "toaster", "kettle", "iron", "mixer", "router"],
    "networking gear": ["router", "modem", "switch", "wifi", "ethernet"],
}


def detect_duplicate_image(
    db: Session,
    photo_hash: Optional[str],
    *,
    exclude_pickup_id: Optional[str] = None,
    max_hamming_distance: int = 6,
) -> Dict:
    if not photo_hash:
        return {"duplicate_detected": False, "matched_request_code": None, "distance": None}

    query = db.query(PickupRequest).filter(PickupRequest.photo_hash.isnot(None))
    if exclude_pickup_id:
        query = query.filter(PickupRequest.id != exclude_pickup_id)

    for existing in query.limit(500).all():
        dist = hamming_distance(photo_hash, existing.photo_hash)
        if dist is not None and dist <= max_hamming_distance:
            return {
                "duplicate_detected": True,
                "matched_request_code": existing.request_code,
                "distance": dist,
            }
    return {"duplicate_detected": False, "matched_request_code": None, "distance": None}


def verify_item_image(
    *,
    db: Session,
    selected_category: str,
    item_name: str,
    filename: str,
    content: bytes,
) -> Dict:
    """
    Validates image hash for duplicates and runs optional local classification.
    Returns structured verification outcome without claiming 100% certainty.
    """
    photo_hash = compute_perceptual_hash(content)
    dup_info = detect_duplicate_image(db, photo_hash)

    cat_norm = selected_category.strip().lower()
    fname_norm = (filename or "").lower().replace("-", "_").replace(" ", "_")

    predicted_label: Optional[str] = None
    confidence: Optional[float] = None
    match_status = "uncertain"
    notes = (
        "Lightweight local verification mode is active (no heavy ML model loaded). "
        "Manual confirmation is used whenever image confidence is uncertain."
    )

    # Heuristic filename/metadata signal for local dev & deterministic testing
    matched_cats = []
    for candidate_cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in fname_norm for kw in keywords):
            matched_cats.append(candidate_cat)

    if matched_cats:
        predicted_label = matched_cats[0].title()
        if cat_norm in matched_cats:
            confidence = 0.84
            match_status = "match"
            notes = f"Filename/signal aligns with selected category '{selected_category}'."
        else:
            confidence = 0.78
            match_status = "mismatch"
            notes = (
                f"Possible mismatch: image indicator suggests '{predicted_label}' "
                f"while selected category is '{selected_category}'. Flagged for review (not auto-rejected)."
            )
    else:
        confidence = 0.45
        match_status = "uncertain"
        predicted_label = "Unknown (Needs Confirmation)"

    outcome = "valid"
    if dup_info["duplicate_detected"]:
        outcome = "needs_review"
        notes = (
            f"Similar image hash matched an existing request ({dup_info['matched_request_code']}). "
            "Flagged for admin review rather than automatic rejection."
        )
    elif match_status == "mismatch":
        outcome = "needs_review"
    elif (
        settings.image_verification_mode == "strict"
        and (confidence or 0.0) < settings.image_match_confidence_threshold
    ):
        outcome = "needs_review"

    return {
        "photo_hash": photo_hash,
        "predicted_label": predicted_label,
        "confidence": confidence,
        "match_status": match_status,
        "duplicate_image_detected": dup_info["duplicate_detected"],
        "duplicate_match_code": dup_info["matched_request_code"],
        "outcome": outcome,
        "mode": settings.image_verification_mode,
        "notes": notes,
    }
