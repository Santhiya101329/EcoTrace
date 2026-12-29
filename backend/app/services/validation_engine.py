"""Smart Request Validation Engine.
Runs 9 automated checks and stores transparent audit records.
Never auto-rejects genuine customers on uncertain AI output alone.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import PickupRequest, RequestValidationResult
from app.utils.json_safe import as_str_id, make_json_safe
from app.services.image_verification import CATEGORY_KEYWORDS, detect_duplicate_image
from app.utils.status_machine import VALID_CATEGORIES


def validate_pickup_request(
    db: Session,
    pickup: PickupRequest,
    *,
    image_predicted_label: str | None = None,
    image_confidence: float | None = None,
) -> Tuple[str, RequestValidationResult]:
    checks: Dict[str, Any] = {}
    review_reasons: list[str] = []
    reject_reasons: list[str] = []

    # 1. Required fields
    required_ok = bool(
        pickup.category
        and pickup.item_name
        and pickup.address_line
        and pickup.city
        and pickup.preferred_date
        and pickup.preferred_time_slot
    )
    checks["required_fields"] = {"passed": required_ok}
    if not required_ok:
        reject_reasons.append("One or more required booking fields are missing.")

    # 2. Valid category
    valid_cats_lower = {c.lower() for c in VALID_CATEGORIES}
    cat_ok = pickup.category.strip().lower() in valid_cats_lower
    checks["valid_category"] = {"passed": cat_ok, "category": pickup.category}
    if not cat_ok:
        reject_reasons.append(f"Unsupported e-waste category '{pickup.category}'.")

    # 3. Valid quantity
    qty_ok = 1 <= pickup.quantity <= 500
    checks["valid_quantity"] = {"passed": qty_ok, "quantity": pickup.quantity}
    if not qty_ok:
        reject_reasons.append("Quantity must be between 1 and 500.")

    # 4. Valid pickup address
    addr_ok = len(pickup.address_line.strip()) >= 6
    checks["valid_address"] = {"passed": addr_ok}
    if not addr_ok:
        reject_reasons.append("Pickup address is too short to locate safely.")

    # 5. Valid coordinates
    coords_ok = (
        -90.0 <= pickup.latitude <= 90.0
        and -180.0 <= pickup.longitude <= 180.0
        and not (pickup.latitude == 0.0 and pickup.longitude == 0.0)
    )
    checks["valid_coordinates"] = {
        "passed": coords_ok,
        "latitude": pickup.latitude,
        "longitude": pickup.longitude,
    }
    if not coords_ok:
        reject_reasons.append("Valid pickup map coordinates are required.")

    # 6. Supported pickup area
    supported = settings.supported_cities_list
    city_ok = pickup.city.strip().lower() in supported
    checks["supported_area"] = {"passed": city_ok, "city": pickup.city}
    if not city_ok:
        review_reasons.append(
            f"City '{pickup.city}' is outside default auto-dispatch zones; routed for admin review."
        )

    # 7. Duplicate request detection (same customer, item, date, slot within 24h)
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    dup_req = (
        db.query(PickupRequest)
        .filter(
            PickupRequest.id != pickup.id,
            PickupRequest.customer_id == pickup.customer_id,
            PickupRequest.item_name == pickup.item_name,
            PickupRequest.category == pickup.category,
            PickupRequest.preferred_date == pickup.preferred_date,
            PickupRequest.preferred_time_slot == pickup.preferred_time_slot,
            PickupRequest.status.notin_(["cancelled", "rejected"]),
            PickupRequest.created_at >= since,
        )
        .first()
    )
    dup_req_detected = dup_req is not None
    checks["duplicate_request"] = {
        "passed": not dup_req_detected,
        "matched_request_code": dup_req.request_code if dup_req else None,
    }
    if dup_req_detected:
        review_reasons.append(
            f"Possible duplicate request matching {dup_req.request_code}; flagged for review."
        )

    # 8. Repeated image submission (perceptual hash)
    dup_img = detect_duplicate_image(db, pickup.photo_hash, exclude_pickup_id=pickup.id)
    dup_img_detected = bool(dup_img["duplicate_detected"])
    checks["duplicate_image"] = {
        "passed": not dup_img_detected,
        "matched_request_code": dup_img["matched_request_code"],
        "distance": dup_img["distance"],
    }
    if dup_img_detected:
        review_reasons.append(
            f"Submitted image closely matches another request ({dup_img['matched_request_code']})."
        )

    # 9. Image and selected item mismatch (uncertain AI output -> review, NEVER auto-reject)
    mismatch_detected = False
    if image_predicted_label and image_predicted_label.lower() != "unknown (needs confirmation)":
        pred_lower = image_predicted_label.strip().lower()
        cat_lower = pickup.category.strip().lower()
        if pred_lower != cat_lower:
            conf = image_confidence if image_confidence is not None else 0.0
            if conf >= settings.image_match_confidence_threshold:
                mismatch_detected = True
                review_reasons.append(
                    f"Image appears to show '{image_predicted_label}' ({conf:.0%} confidence) "
                    f"but selected category is '{pickup.category}'. Please re-upload or wait for review."
                )
            else:
                review_reasons.append(
                    f"Uncertain image classification ('{image_predicted_label}', {conf:.0%}). "
                    "Routed for gentle review — genuine submissions are never auto-rejected on low confidence."
                )

    # Also gentle check: item_name matches clearly different category keyword
    if not mismatch_detected and cat_ok:
        name_lower = pickup.item_name.lower()
        for other_cat, kws in CATEGORY_KEYWORDS.items():
            if other_cat == pickup.category.strip().lower():
                continue
            if other_cat in ("laptop", "television", "smartphone", "printer") and any(
                f" {kw}" in f" {name_lower}" for kw in kws
            ):
                if not any(
                    kw in name_lower for kw in CATEGORY_KEYWORDS.get(pickup.category.strip().lower(), [])
                ):
                    review_reasons.append(
                        f"Item name '{pickup.item_name}' mentions '{other_cat}' while category is '{pickup.category}'."
                    )
                    break

    checks["image_item_match"] = {
        "passed": not mismatch_detected,
        "predicted_label": image_predicted_label,
        "confidence": image_confidence,
    }

    if reject_reasons:
        outcome = "rejected"
        summary = " | ".join(reject_reasons)
    elif review_reasons:
        outcome = "needs_review"
        summary = " | ".join(review_reasons)
    else:
        outcome = "valid"
        summary = "All automated validation checks passed. Eligible for automatic collector assignment."

    result = RequestValidationResult(
        pickup_request_id=as_str_id(pickup.id) or "",
        outcome=outcome,
        checks_json=make_json_safe(checks),
        image_predicted_label=image_predicted_label,
        image_confidence=image_confidence,
        duplicate_image_detected=dup_img_detected,
        duplicate_request_detected=dup_req_detected,
        summary=summary,
    )
    db.add(result)
    return outcome, result
