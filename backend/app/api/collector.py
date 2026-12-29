"""Collector assignment, active trip GPS tracking, and photo + auto-GPS collection proof routes."""
from datetime import datetime, timezone
import math
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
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
from app.services.storage_service import save_upload_file, validate_and_read_upload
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

    results = []
    for a in assignments:
        pickup = pickups_by_id.get(str(a.pickup_request_id))
        handover = handovers_by_pickup.get(str(a.pickup_request_id))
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
                    "verified_distance_meters": handover.verified_distance_meters if handover else None,
                    "verified_accuracy_meters": handover.verified_accuracy_meters if handover else None,
                    "evidence_photo_url": handover.evidence_photo_url if handover else None,
                    "customer_confirmed": handover.customer_confirmed if handover else False,
                    "collector_confirmed": handover.collector_confirmed if handover else False,
                    "actual_measured_weight_kg": handover.actual_measured_weight_kg if handover else None,
                    "completed_at": handover.completed_at if handover else None,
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


def _validate_geofence(
    *,
    collector_lat: float,
    collector_lng: float,
    accuracy_meters: float,
    pickup_lat: float,
    pickup_lng: float,
) -> float:
    if not (
        math.isfinite(collector_lat)
        and math.isfinite(collector_lng)
        and math.isfinite(accuracy_meters)
        and -90.0 <= collector_lat <= 90.0
        and -180.0 <= collector_lng <= 180.0
        and 0.0 <= accuracy_meters <= 5000.0
    ):
        raise HTTPException(status_code=400, detail="Invalid GPS coordinates or accuracy reading.")

    dist_m = haversine_meters(collector_lat, collector_lng, pickup_lat, pickup_lng)
    if accuracy_meters > settings.max_gps_accuracy_meters:
        raise HTTPException(
            status_code=400,
            detail=(
                f"GPS accuracy ({accuracy_meters:.0f}m) is too low. "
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
    return dist_m


def _finalize_collection(
    *,
    db: Session,
    assignment: Assignment,
    pickup: PickupRequest,
    handover: Handover,
    current_user: User,
    actual_measured_weight_kg: Optional[float],
    dist_m: float,
    accuracy_meters: float,
):
    now = datetime.now(timezone.utc)
    handover.gps_verified = True
    handover.verified_distance_meters = round(dist_m, 2)
    handover.verified_accuracy_meters = accuracy_meters
    handover.collector_confirmed = True
    handover.customer_confirmed = True
    handover.completed_at = now

    if actual_measured_weight_kg is not None:
        if not math.isfinite(actual_measured_weight_kg) or actual_measured_weight_kg <= 0 or actual_measured_weight_kg > 5000:
            raise HTTPException(status_code=400, detail="Measured weight must be between 0.01 and 5000 kg.")
        handover.actual_measured_weight_kg = actual_measured_weight_kg
        handover.weight_status = "unverified"
        pickup.actual_measured_weight_kg = actual_measured_weight_kg
        pickup.weight_verification_status = "unverified"
        for item in pickup.items:
            item.actual_weight_kg = actual_measured_weight_kg
            item.weight_verified = False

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
    assignment.arrived_at = assignment.arrived_at or now
    assignment.completed_at = now

    profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if profile and profile.active_workload > 0:
        profile.active_workload -= 1

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old_status,
        to_status="collected",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=(
            f"Collection completed with in-app photo proof and automatic GPS verification "
            f"({round(dist_m, 1)}m from pickup pin, ±{accuracy_meters:.0f}m accuracy)."
        ),
        metadata={
            "actual_measured_weight_kg": actual_measured_weight_kg,
            "distance_meters": round(dist_m, 2),
            "accuracy_meters": accuracy_meters,
            "evidence_photo_url": handover.evidence_photo_url,
        },
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="collection_proof_completed",
        entity_type="pickup_request",
        entity_id=pickup.id,
        details={
            "assignment_id": str(assignment.id),
            "evidence_photo_url": handover.evidence_photo_url,
            "distance_meters": round(dist_m, 2),
            "accuracy_meters": accuracy_meters,
            "weight_kg": actual_measured_weight_kg,
            "weight_status": pickup.weight_verification_status,
        },
    )
    create_notification(
        db,
        user_id=pickup.customer_id,
        title=f"E-waste collected: {pickup.request_code}",
        body="Your collector completed pickup with photo proof and GPS verification. Track it to the authorized recycler via QR passport.",
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )


@router.post("/assignments/{assignment_id}/collect-proof")
async def complete_collection_with_proof(
    assignment_id: str,
    file: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    accuracy_meters: float = Form(...),
    actual_measured_weight_kg: Optional[float] = Form(default=None),
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    """Completes e-waste collection ONLY after validating BOTH:
    1) collector's automatic GPS location against the customer's pickup geofence & accuracy limit
    2) uploaded collection-proof photo (MIME + magic bytes + private storage)
    """
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    if not assignment.is_active or assignment.status in ("completed", "cancelled", "rejected", "timed_out"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot complete collection for assignment in status '{assignment.status}'.",
        )

    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if pickup.status in ("collected", "received", "processed", "cancelled", "rejected"):
        raise HTTPException(status_code=409, detail=f"Pickup is already in status '{pickup.status}'.")

    dist_m = _validate_geofence(
        collector_lat=latitude,
        collector_lng=longitude,
        accuracy_meters=accuracy_meters,
        pickup_lat=pickup.latitude,
        pickup_lng=pickup.longitude,
    )

    content, content_type = await validate_and_read_upload(file, allow_pdf=False)
    stored_ref, _saved_name = await save_upload_file(content, content_type, folder="evidence")

    now = datetime.now(timezone.utc)
    db.add(
        TripLocation(
            assignment_id=assignment.id,
            collector_id=current_user.id,
            latitude=latitude,
            longitude=longitude,
            accuracy_meters=accuracy_meters,
            distance_to_pickup_meters=round(dist_m, 2),
            within_geofence=True,
        )
    )
    profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == current_user.id).first()
    if profile:
        profile.current_latitude = latitude
        profile.current_longitude = longitude
        profile.last_location_at = now

    handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
    if not handover:
        handover = Handover(
            pickup_request_id=pickup.id,
            assignment_id=assignment.id,
            otp_hash="PHOTO_GPS_PROOF",
            otp_expires_at=now,
            otp_verified=False,
            evidence_photo_url=stored_ref,
        )
        db.add(handover)
        db.flush()
    else:
        handover.assignment_id = assignment.id
        handover.otp_hash = "PHOTO_GPS_PROOF"
        handover.evidence_photo_url = stored_ref

    _finalize_collection(
        db=db,
        assignment=assignment,
        pickup=pickup,
        handover=handover,
        current_user=current_user,
        actual_measured_weight_kg=actual_measured_weight_kg,
        dist_m=dist_m,
        accuracy_meters=accuracy_meters,
    )
    db.commit()

    return {
        "pickup_id": pickup.id,
        "assignment_id": assignment.id,
        "status": "collected",
        "message": "E-waste collection completed successfully",
        "gps_verified": True,
        "distance_meters": round(dist_m, 2),
        "accuracy_meters": accuracy_meters,
        "evidence_photo_url": stored_ref,
        "assigned_recycler_id": pickup.assigned_recycler_id,
    }


@router.post("/assignments/{assignment_id}/complete")
def complete_assignment(
    assignment_id: str,
    payload: HandoverCompleteRequest,
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    """Completes an assignment ONLY if valid photo + GPS proof already exist (no bypass)."""
    assignment = _get_owned_assignment(db, assignment_id, current_user)
    pickup = db.query(PickupRequest).filter(PickupRequest.id == assignment.pickup_request_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")

    handover = db.query(Handover).filter(Handover.pickup_request_id == pickup.id).first()
    if not handover or not handover.gps_verified or not (handover.evidence_photo_url or payload.evidence_photo_url):
        raise HTTPException(
            status_code=400,
            detail="Collection-proof photo and automatic GPS verification are required to complete collection.",
        )

    if payload.evidence_photo_url and not handover.evidence_photo_url:
        handover.evidence_photo_url = payload.evidence_photo_url

    _finalize_collection(
        db=db,
        assignment=assignment,
        pickup=pickup,
        handover=handover,
        current_user=current_user,
        actual_measured_weight_kg=payload.actual_measured_weight_kg,
        dist_m=handover.verified_distance_meters or 0.0,
        accuracy_meters=handover.verified_accuracy_meters or 0.0,
    )
    db.commit()

    return {
        "pickup_id": pickup.id,
        "status": "collected",
        "message": "E-waste collection completed successfully",
        "assigned_recycler_id": pickup.assigned_recycler_id,
        "actual_measured_weight_kg": pickup.actual_measured_weight_kg,
        "weight_verification_status": pickup.weight_verification_status,
    }
