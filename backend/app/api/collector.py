"""Collector assignment, active trip GPS tracking, geofence arrival, and handover completion routes."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.rls import system_task_db
from app.models.entities import (
    Assignment,
    CollectorProfile,
    Handover,
    PickupRequest,
    RecyclerProfile,
    TripLocation,
    User,
)
from app.repositories.audit_repo import record_audit_log, record_status_change
from app.schemas.operations import (
    AssignmentActionRequest,
    HandoverCompleteRequest,
    LocationUpdateRequest,
)
from app.services.assignment_engine import auto_assign_collector
from app.services.notification_service import create_notification
from app.services.otp_service import compute_otp_state
from app.utils.geo import build_google_maps_url, haversine_meters

router = APIRouter(tags=["Collector & Trips"])


def _get_owned_assignment(db: Session, assignment_id: str, collector: User) -> Assignment:
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if collector.role != "admin" and assignment.collector_id != collector.id:
        raise HTTPException(status_code=403, detail="You are not assigned to this pickup.")
    return assignment


@router.get("/collector/assignments")
def list_collector_assignments(
    current_user: User = Depends(require_roles("collector", "admin")),
    db: Session = Depends(get_db),
):
    query = db.query(Assignment)
    if current_user.role == "collector":
        query = query.filter(Assignment.collector_id == current_user.id)
    assignments = query.order_by(Assignment.created_at.desc()).all()
    if not assignments:
        return []

    pickup_ids = [a.pickup_request_id for a in assignments]
    asg_ids = [a.id for a in assignments]
    pickups_by_id = {
        str(p.id): p
        for p in db.query(PickupRequest)
        .options(joinedload(PickupRequest.items))
        .filter(PickupRequest.id.in_(pickup_ids))
        .all()
    }
    handovers_by_pickup = {
        str(h.pickup_request_id): h
        for h in db.query(Handover).filter(Handover.pickup_request_id.in_(pickup_ids)).all()
    }
    cust_ids = {p.customer_id for p in pickups_by_id.values() if p.customer_id}
    customers_by_id = (
        {str(u.id): u for u in db.query(User).filter(User.id.in_(cust_ids)).all()}
        if cust_ids
        else {}
    )

    results = []
    for a in assignments:
        pickup = pickups_by_id.get(str(a.pickup_request_id))
        handover = handovers_by_pickup.get(str(a.pickup_request_id))
        cust = customers_by_id.get(str(pickup.customer_id)) if pickup else None
        otp_state = compute_otp_state(handover, customer_email=cust.email if cust else None)
        results.append(
            {
                "id": a.id,
                "pickup_request_id": a.pickup_request_id,
                "collector_id": a.collector_id,
                "status": a.status,
                "distance_km": a.distance_km,
                "assignment_score": a.assignment_score,
                "assignment_reason": a.assignment_reason,
                "attempt_number": a.attempt_number,
                "is_active": a.is_active,
                "offered_at": a.offered_at,
                "started_trip_at": a.started_trip_at,
                "arrived_at": a.arrived_at,
                "completed_at": a.completed_at,
                "navigation_url": build_google_maps_url(pickup.latitude, pickup.longitude) if pickup else None,
                "handover": {
                    "id": handover.id if handover else None,
                    "gps_verified": handover.gps_verified if handover else False,
                    "customer_confirmed": handover.customer_confirmed if handover else False,
                    "collector_confirmed": handover.collector_confirmed if handover else False,
                    "actual_measured_weight_kg": handover.actual_measured_weight_kg if handover else None,
                    **otp_state,
                },
                "pickup": {
                    "id": pickup.id,
                    "request_code": pickup.request_code,
                    "category": pickup.category,
                    "item_name": pickup.item_name,
                    "quantity": pickup.quantity,
                    "address_line": pickup.address_line,
                    "city": pickup.city,
                    "latitude": pickup.latitude,
                    "longitude": pickup.longitude,
                    "preferred_date": str(pickup.preferred_date),
                    "preferred_time_slot": pickup.preferred_time_slot,
                    "status": pickup.status,
                    "qr_id": pickup.items[0].qr_id if pickup.items else None,
                }
                if pickup
                else None,
            }
        )
    return results


@router.post("/assignments/{assignment_id}/accept")
def accept_assignment(
    assignment_id: str,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if assignment.status != "offered" or not assignment.is_active:
        raise HTTPException(status_code=409, detail=f"Cannot accept assignment in status '{assignment.status}'.")
    assignment.status = "accepted"
    assignment.responded_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="assignment_accepted",
        entity_type="assignment",
        entity_id=assignment.id,
    )
    db.commit()
    return {"id": assignment.id, "status": assignment.status}


@router.post("/assignments/{assignment_id}/reject")
def reject_assignment(
    assignment_id: str,
    payload: AssignmentActionRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if assignment.status not in ("offered", "accepted") or not assignment.is_active:
        raise HTTPException(status_code=409, detail=f"Cannot reject assignment in status '{assignment.status}'.")

    assignment.status = "rejected"
    assignment.is_active = False
    assignment.rejection_reason = payload.reason or "Rejected by collector"
    assignment.responded_at = datetime.now(timezone.utc)

    profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if profile and profile.active_workload > 0:
        profile.active_workload -= 1

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if pickup:
        old_status = pickup.status
        pickup.status = "approved"
        record_status_change(
            db,
            pickup_request_id=pickup.id,
            from_status=old_status,
            to_status="approved",
            changed_by=current_user.id,
            actor_role=current_user.role,
            reason=f"Collector rejected assignment: {assignment.rejection_reason}. Triggering reassignment.",
        )

    db.commit()

    # Automatic reassignment excluding collectors who already rejected this pickup
    reassigned_id = None
    final_pickup_status = pickup.status if pickup else None
    if pickup:
        pickup_id_val = pickup.id
        with system_task_db(db) as sys_db:
            sys_pickup = sys_db.query(PickupRequest).filter(PickupRequest.id == pickup_id_val).first()
            if sys_pickup:
                past_collectors = {
                    a.collector_id
                    for a in sys_db.query(Assignment)
                    .filter(Assignment.pickup_request_id == sys_pickup.id, Assignment.status == "rejected")
                    .all()
                }
                reassigned = auto_assign_collector(
                    sys_db,
                    sys_pickup,
                    exclude_collector_ids=past_collectors,
                    actor_role="system",
                )
                reassigned_id = reassigned.id if reassigned else None
                final_pickup_status = sys_pickup.status

    return {
        "id": assignment.id,
        "status": "rejected",
        "reassigned": reassigned_id is not None,
        "new_assignment_id": reassigned_id,
        "pickup_status": final_pickup_status,
    }


@router.post("/assignments/{assignment_id}/start-trip")
def start_trip(
    assignment_id: str,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if assignment.status not in ("accepted", "offered") or not assignment.is_active:
        raise HTTPException(status_code=409, detail=f"Cannot start trip from status '{assignment.status}'.")

    now = datetime.now(timezone.utc)
    assignment.status = "on_the_way"
    assignment.started_trip_at = now
    if not assignment.responded_at:
        assignment.responded_at = now

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if pickup:
        old = pickup.status
        pickup.status = "on_the_way"
        for item in pickup.items:
            item.passport_status = "on_the_way"
        record_status_change(
            db,
            pickup_request_id=pickup.id,
            from_status=old,
            to_status="on_the_way",
            changed_by=current_user.id,
            actor_role=current_user.role,
            reason="Collector started pickup trip (GPS tracking enabled only during active trip).",
        )
        create_notification(
            db,
            user_id=pickup.customer_id,
            title=f"Collector on the way: {pickup.request_code}",
            body="Your EcoTrace collector has started the trip to your pickup location.",
            notification_type="status_update",
            related_entity_type="pickup_request",
            related_entity_id=pickup.id,
        )
    db.commit()
    return {"id": assignment.id, "status": assignment.status, "started_trip_at": now}


@router.post("/assignments/{assignment_id}/location")
def update_trip_location(
    assignment_id: str,
    payload: LocationUpdateRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if assignment.status not in ("on_the_way", "arrived") or not assignment.is_active:
        raise HTTPException(
            status_code=409,
            detail="GPS updates are accepted ONLY during an active trip.",
        )

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    dist_m = haversine_meters(payload.latitude, payload.longitude, pickup.latitude, pickup.longitude)
    accuracy_ok = payload.accuracy_meters <= settings.max_gps_accuracy_meters
    within_geofence = dist_m <= settings.geofence_radius_meters and accuracy_ok

    loc = TripLocation(
        assignment_id=assignment.id,
        collector_id=current_user.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        distance_to_pickup_meters=round(dist_m, 2),
        within_geofence=within_geofence,
    )
    db.add(loc)

    profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if profile:
        profile.current_latitude = payload.latitude
        profile.current_longitude = payload.longitude
        profile.last_location_at = datetime.now(timezone.utc)

    db.commit()
    return {
        "distance_to_pickup_meters": round(dist_m, 2),
        "geofence_radius_meters": settings.geofence_radius_meters,
        "accuracy_meters": payload.accuracy_meters,
        "accuracy_acceptable": accuracy_ok,
        "within_geofence": within_geofence,
    }


@router.post("/assignments/{assignment_id}/arrived")
def mark_arrived(
    assignment_id: str,
    payload: LocationUpdateRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if assignment.status not in ("on_the_way", "arrived") or not assignment.is_active:
        raise HTTPException(status_code=409, detail="Trip must be active ('on_the_way') to verify arrival.")

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    dist_m = haversine_meters(payload.latitude, payload.longitude, pickup.latitude, pickup.longitude)
    if payload.accuracy_meters > settings.max_gps_accuracy_meters:
        raise HTTPException(
            status_code=400,
            detail=(
                f"GPS accuracy ({payload.accuracy_meters:.0f}m) is too low. "
                f"Maximum allowed is {settings.max_gps_accuracy_meters:.0f}m."
            ),
        )
    if dist_m > settings.geofence_radius_meters:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Outside geofence: collector is {dist_m:.1f}m from pickup coordinates "
                f"(required <= {settings.geofence_radius_meters:.0f}m)."
            ),
        )

    now = datetime.now(timezone.utc)
    assignment.status = "arrived"
    assignment.arrived_at = now

    db.add(
        TripLocation(
            assignment_id=assignment.id,
            collector_id=current_user.id,
            latitude=payload.latitude,
            longitude=payload.longitude,
            accuracy_meters=payload.accuracy_meters,
            distance_to_pickup_meters=round(dist_m, 2),
            within_geofence=True,
        )
    )

    handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
    if handover:
        handover.gps_verified = True
        handover.verified_distance_meters = round(dist_m, 2)
        handover.verified_accuracy_meters = payload.accuracy_meters
    else:
        # Placeholder row until OTP is generated (invalid dummy hash cannot match any 6-digit OTP)
        handover = Handover(
            pickup_request_id=pickup.id,
            assignment_id=assignment.id,
            otp_hash="PENDING_GENERATION",
            otp_expires_at=now,
            gps_verified=True,
            verified_distance_meters=round(dist_m, 2),
            verified_accuracy_meters=payload.accuracy_meters,
        )
        db.add(handover)

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="gps_arrival_verified",
        entity_type="assignment",
        entity_id=assignment.id,
        details={"distance_meters": round(dist_m, 2), "accuracy_meters": payload.accuracy_meters},
    )
    db.commit()
    db.refresh(handover)
    return {
        "assignment_id": assignment.id,
        "handover_id": handover.id,
        "status": "arrived",
        "gps_verified": True,
        "distance_meters": round(dist_m, 2),
    }


@router.post("/assignments/{assignment_id}/complete")
def complete_assignment(
    assignment_id: str,
    payload: HandoverCompleteRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
    if not handover or not handover.otp_verified:
        raise HTTPException(status_code=400, detail="Customer OTP must be verified before completion.")
    if not (payload.customer_confirmed and payload.collector_confirmed):
        raise HTTPException(status_code=400, detail="Both customer and collector handover confirmations are required.")

    now = datetime.now(timezone.utc)
    handover.customer_confirmed = True
    handover.collector_confirmed = True
    handover.completed_at = now
    if payload.evidence_photo_url:
        handover.evidence_photo_url = payload.evidence_photo_url
    if payload.actual_measured_weight_kg is not None:
        handover.actual_measured_weight_kg = payload.actual_measured_weight_kg
        handover.weight_status = "unverified"
        pickup.actual_measured_weight_kg = payload.actual_measured_weight_kg
        pickup.weight_verification_status = "unverified"
        for item in pickup.items:
            item.actual_weight_kg = payload.actual_measured_weight_kg
            item.weight_verified = False

    # Assign an authorized recycler in the same city automatically if none assigned yet
    if not pickup.assigned_recycler_id:
        recycler = (
            db.query(RecyclerProfile)
            .filter(
                RecyclerProfile.is_authorized.is_(True),
                RecyclerProfile.service_city.ilike(pickup.city),
            )
            .first()
        )
        if not recycler:
            recycler = db.query(RecyclerProfile).filter(RecyclerProfile.is_authorized.is_(True)).first()
        if recycler:
            pickup.assigned_recycler_id = recycler.id

    old_status = pickup.status
    pickup.status = "collected"
    for item in pickup.items:
        item.passport_status = "collected"

    assignment.status = "completed"
    assignment.is_active = False
    assignment.completed_at = now

    profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if profile and profile.active_workload > 0:
        profile.active_workload -= 1

    gps_label = "verified" if handover.gps_verified else "not recorded"
    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old_status,
        to_status="collected",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=f"Handover completed using verified customer Email OTP (GPS geofence: {gps_label}).",
        metadata={"actual_measured_weight_kg": payload.actual_measured_weight_kg, "gps_verified": handover.gps_verified},
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="handover_completed",
        entity_type="pickup_request",
        entity_id=pickup.id,
        details={
            "weight_kg": payload.actual_measured_weight_kg,
            "weight_status": pickup.weight_verification_status,
            "otp_verified": handover.otp_verified,
            "gps_verified": handover.gps_verified,
        },
    )
    create_notification(
        db,
        user_id=pickup.customer_id,
        title=f"Pickup collected: {pickup.request_code}",
        body="Your e-waste handover is verified. Track it to the authorized recycler using your QR passport.",
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    db.commit()

    return {
        "pickup_id": pickup.id,
        "status": "collected",
        "assigned_recycler_id": pickup.assigned_recycler_id,
        "actual_measured_weight_kg": pickup.actual_measured_weight_kg,
        "weight_verification_status": pickup.weight_verification_status,
    }
