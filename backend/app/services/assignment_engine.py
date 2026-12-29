"""Rule-based Smart Automatic Collector Assignment Engine.
NO AI is used for core assignment decisions.
Uses Haversine distance, availability, active workload, capacity, service area,
priority, and DB concurrency safety (preventing duplicate active assignments).
"""
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.entities import Assignment, CollectorProfile, PickupRequest, User
from app.repositories.audit_repo import record_audit_log, record_status_change
from app.services.notification_service import create_notification
from app.utils.geo import haversine_km

PRIORITY_BONUS = {"bulk": 12.0, "high": 8.0, "normal": 0.0, "low": -2.0}


def _rank_eligible_collectors(
    db: Session,
    pickup: PickupRequest,
    *,
    exclude_collector_ids: Optional[set[str]] = None,
) -> List[Tuple[float, float, CollectorProfile, User, str]]:
    excluded = exclude_collector_ids or set()
    rows = (
        db.query(CollectorProfile, User)
        .join(User, User.id == CollectorProfile.user_id)
        .filter(
            User.role == "collector",
            User.is_active.is_(True),
            User.is_approved.is_(True),
            CollectorProfile.is_available.is_(True),
            CollectorProfile.active_workload < CollectorProfile.max_capacity,
        )
        .all()
    )

    ranked: List[Tuple[float, float, CollectorProfile, User, str]] = []
    city_lower = pickup.city.strip().lower()

    for profile, user in rows:
        if user.id in excluded:
            continue
        if profile.service_city.strip().lower() != city_lower:
            continue

        if profile.current_latitude is not None and profile.current_longitude is not None:
            dist_km = haversine_km(
                profile.current_latitude,
                profile.current_longitude,
                pickup.latitude,
                pickup.longitude,
            )
            if dist_km > profile.service_area_radius_km:
                continue
        else:
            # Collector has not shared base GPS yet; assume mid-radius penalty
            dist_km = profile.service_area_radius_km * 0.6

        load_ratio = profile.active_workload / max(1, profile.max_capacity)
        # Higher score = better fit
        score = (
            100.0
            - (dist_km * 4.0)
            - (load_ratio * 30.0)
            + (profile.rating * 3.0)
            + PRIORITY_BONUS.get(pickup.priority, 0.0)
        )
        reason = (
            f"Rule-based rank: distance={dist_km:.2f} km, "
            f"workload={profile.active_workload}/{profile.max_capacity}, "
            f"city={profile.service_city}, priority={pickup.priority}, score={score:.1f}"
        )
        ranked.append((score, dist_km, profile, user, reason))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    return ranked


def auto_assign_collector(
    db: Session,
    pickup: PickupRequest,
    *,
    exclude_collector_ids: Optional[set[str]] = None,
    actor_id: Optional[str] = None,
    actor_role: str = "system",
    forced_collector_id: Optional[str] = None,
    manual_reason: Optional[str] = None,
) -> Optional[Assignment]:
    """
    Atomically assigns the best eligible collector to an approved/assignment_failed pickup.
    Prevents duplicate active assignments and overloading collectors.
    """
    existing_active = (
        db.query(Assignment)
        .filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True))
        .first()
    )
    if existing_active:
        return existing_active

    previous_attempts = (
        db.query(Assignment).filter(Assignment.pickup_request_id == pickup.id).count()
    )

    if forced_collector_id:
        profile = (
            db.query(CollectorProfile)
            .join(User, User.id == CollectorProfile.user_id)
            .filter(
                User.id == forced_collector_id,
                User.role == "collector",
                User.is_active.is_(True),
                User.is_approved.is_(True),
            )
            .first()
        )
        if not profile:
            return None
        if profile.active_workload >= profile.max_capacity:
            return None
        dist_km = 0.0
        if profile.current_latitude is not None and profile.current_longitude is not None:
            dist_km = haversine_km(
                profile.current_latitude,
                profile.current_longitude,
                pickup.latitude,
                pickup.longitude,
            )
        chosen = (100.0, dist_km, profile, profile.user, manual_reason or "Manual admin assignment")
    else:
        ranked = _rank_eligible_collectors(
            db, pickup, exclude_collector_ids=exclude_collector_ids
        )
        if not ranked:
            old_status = pickup.status
            pickup.status = "assignment_failed"
            record_status_change(
                db,
                pickup_request_id=pickup.id,
                from_status=old_status,
                to_status="assignment_failed",
                changed_by=actor_id,
                actor_role=actor_role,
                reason="No eligible available collector within service city/radius/capacity.",
            )
            record_audit_log(
                db,
                actor_id=actor_id,
                actor_role=actor_role,
                action="collector_assignment_failed",
                entity_type="pickup_request",
                entity_id=pickup.id,
                details={"city": pickup.city, "excluded_count": len(exclude_collector_ids or ())},
            )
            db.commit()
            return None
        chosen = ranked[0]

    score, dist_km, profile, collector_user, reason = chosen

    # Guard workload increment atomically
    updated = (
        db.query(CollectorProfile)
        .filter(
            CollectorProfile.id == profile.id,
            CollectorProfile.active_workload < CollectorProfile.max_capacity,
        )
        .update({"active_workload": CollectorProfile.active_workload + 1})
    )
    if updated == 0:
        db.rollback()
        return None

    assignment = Assignment(
        pickup_request_id=pickup.id,
        collector_id=collector_user.id,
        status="offered",
        distance_km=round(dist_km, 3),
        assignment_score=round(score, 3),
        assignment_reason=reason,
        attempt_number=previous_attempts + 1,
        is_active=True,
        offered_at=datetime.now(timezone.utc),
    )
    db.add(assignment)

    old_status = pickup.status
    pickup.status = "assigned"
    for item in pickup.items:
        item.passport_status = "assigned"

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old_status,
        to_status="assigned",
        changed_by=actor_id,
        actor_role=actor_role,
        reason=reason,
        metadata={"collector_id": collector_user.id, "attempt": previous_attempts + 1},
    )
    record_audit_log(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="collector_assigned",
        entity_type="assignment",
        entity_id=pickup.id,
        details={"collector_id": collector_user.id, "reason": reason},
    )
    create_notification(
        db,
        user_id=collector_user.id,
        title=f"New pickup assigned: {pickup.request_code}",
        body=f"{pickup.item_name} ({pickup.category}) in {pickup.city} on {pickup.preferred_date}.",
        notification_type="assignment",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    create_notification(
        db,
        user_id=pickup.customer_id,
        title=f"Collector assigned for {pickup.request_code}",
        body="A verified EcoTrace collector has been assigned to your pickup request.",
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )

    try:
        db.commit()
        db.refresh(assignment)
        return assignment
    except IntegrityError:
        db.rollback()
        return (
            db.query(Assignment)
            .filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True))
            .first()
        )
