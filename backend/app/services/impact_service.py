"""Environmental impact metrics & documented conversion-factor estimates.
Supports strict customer/role isolation and honest empty states.
Never invents fake environmental savings or treats unverified weight as verified.
"""
from collections import defaultdict
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.entities import Assignment, Certificate, Item, PickupRequest, User

# Documented indicative recovery estimates (labeled explicitly as estimates).
# Based on conservative e-waste material recovery assumptions for educational display.
ESTIMATED_CO2_AVOIDED_KG_PER_KG_VERIFIED = 1.44


def compute_impact_dashboard(db: Session, current_user: Optional[User] = None) -> Dict[str, Any]:
    collected_statuses = {"collected", "received", "processed"}
    received_statuses = {"received", "processed"}

    pickup_query = db.query(PickupRequest)
    item_query = db.query(Item).join(PickupRequest, PickupRequest.id == Item.pickup_request_id)
    cert_query = (
        db.query(Certificate)
        .join(Item, Item.id == Certificate.item_id)
        .join(PickupRequest, PickupRequest.id == Item.pickup_request_id)
        .filter(Certificate.status == "verified")
    )

    scope = "platform"
    if current_user is not None:
        if current_user.role == "customer":
            scope = "customer"
            pickup_query = pickup_query.filter(PickupRequest.customer_id == current_user.id)
            item_query = item_query.filter(PickupRequest.customer_id == current_user.id)
            cert_query = cert_query.filter(PickupRequest.customer_id == current_user.id)
        elif current_user.role == "collector":
            scope = "collector"
            assigned_ids = [
                a.pickup_request_id
                for a in db.query(Assignment.pickup_request_id)
                .filter(Assignment.collector_id == current_user.id)
                .all()
            ]
            if not assigned_ids:
                pickup_query = pickup_query.filter(PickupRequest.id == "__none__")
                item_query = item_query.filter(PickupRequest.id == "__none__")
                cert_query = cert_query.filter(PickupRequest.id == "__none__")
            else:
                pickup_query = pickup_query.filter(PickupRequest.id.in_(assigned_ids))
                item_query = item_query.filter(PickupRequest.id.in_(assigned_ids))
                cert_query = cert_query.filter(PickupRequest.id.in_(assigned_ids))
        elif current_user.role == "recycler":
            scope = "recycler"
            rec_id = current_user.recycler_profile.id if current_user.recycler_profile else "__none__"
            pickup_query = pickup_query.filter(PickupRequest.assigned_recycler_id == rec_id)
            item_query = item_query.filter(PickupRequest.assigned_recycler_id == rec_id)
            cert_query = cert_query.filter(PickupRequest.assigned_recycler_id == rec_id)

    scoped_pickups = pickup_query.filter(PickupRequest.status.in_(collected_statuses)).all()
    scoped_items = item_query.filter(Item.passport_status.in_(collected_statuses)).all()
    verified_certs = cert_query.count()

    total_collected = sum(p.quantity for p in scoped_pickups)
    total_received = sum(p.quantity for p in scoped_pickups if p.status in received_statuses)
    total_processed = sum(p.quantity for p in scoped_pickups if p.status == "processed")

    verified_weight_kg = 0.0
    unverified_weight_kg = 0.0
    category_counts: Dict[str, int] = defaultdict(int)
    monthly_counts: Dict[str, int] = defaultdict(int)

    for item in scoped_items:
        category_counts[item.category] += item.quantity
        if item.actual_weight_kg:
            if item.weight_verified:
                verified_weight_kg += item.actual_weight_kg
            else:
                unverified_weight_kg += item.actual_weight_kg

    for p in scoped_pickups:
        if p.created_at:
            month_key = p.created_at.strftime("%Y-%m")
            monthly_counts[month_key] += p.quantity

    estimated_co2_saved_kg = round(
        verified_weight_kg * ESTIMATED_CO2_AVOIDED_KG_PER_KG_VERIFIED, 2
    )

    return {
        "scope": scope,
        "has_completed_pickups": total_collected > 0,
        "total_collected_items": total_collected,
        "total_received_items": total_received,
        "verified_processed_items": total_processed,
        "verified_actual_weight_kg": round(verified_weight_kg, 2),
        "unverified_measured_weight_kg": round(unverified_weight_kg, 2),
        "verified_certificates": verified_certs,
        "estimated_co2_avoided_kg": estimated_co2_saved_kg,
        "impact_estimate_note": (
            "CO2 avoidance is an ESTIMATE calculated only from verified actual measured weight "
            f"using factor {ESTIMATED_CO2_AVOIDED_KG_PER_KG_VERIFIED} kg CO2e / kg e-waste. "
            "Unverified or unweighed items are excluded."
        ),
        "by_category": [
            {"category": cat, "count": cnt}
            for cat, cnt in sorted(category_counts.items(), key=lambda kv: -kv[1])
        ],
        "monthly_collection": [
            {"month": month, "count": cnt}
            for month, cnt in sorted(monthly_counts.items())
        ],
    }
