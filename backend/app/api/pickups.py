"""Customer pickup request routes with automatic queue-backed validation & assignment."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rls import system_task_db
from app.models.entities import Assignment, Handover, Item, PickupRequest, PickupStatusHistory, RequestValidationResult, User
from app.repositories.audit_repo import record_audit_log, record_status_change
from app.schemas.pickup import (
    PickupCancelRequest,
    PickupCreateRequest,
    PickupResponse,
)
from app.services.job_queue import drain_queue, enqueue_job
from app.utils.crypto import generate_qr_id, generate_request_code
from app.utils.pagination import paginate_query
from app.utils.status_machine import ensure_valid_transition

router = APIRouter(prefix="/pickups", tags=["Pickups"])


def _ensure_pickup_access(db: Session, pickup: PickupRequest, user: User) -> None:
    if user.role == "admin":
        return
    if user.role == "customer" and pickup.customer_id == user.id:
        return
    if user.role == "collector":
        assigned = (
            db.query(Assignment)
            .filter(Assignment.pickup_request_id == pickup.id, Assignment.collector_id == user.id)
            .first()
        )
        if assigned:
            return
    if user.role == "recycler" and user.recycler_profile and pickup.assigned_recycler_id == user.recycler_profile.id:
        return
    raise HTTPException(status_code=403, detail="You do not have permission to access this pickup request.")


@router.post("", response_model=PickupResponse, status_code=status.HTTP_201_CREATED)
def create_pickup(
    payload: PickupCreateRequest,
    process_immediately: bool = Query(default=True, description="Run validation queue synchronously for responsive local UX."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in ("customer", "admin"):
        raise HTTPException(status_code=403, detail="Only customers can book pickup requests.")

    # NOTE: No customer estimated_weight field is requested or stored here.
    pickup = PickupRequest(
        request_code=generate_request_code(),
        customer_id=current_user.id,
        category=payload.category.strip(),
        item_name=payload.item_name.strip(),
        quantity=payload.quantity,
        description=payload.description,
        photo_url=payload.photo_url,
        photo_hash=payload.photo_hash,
        address_line=payload.address_line.strip(),
        city=payload.city.strip(),
        postal_code=payload.postal_code,
        latitude=payload.latitude,
        longitude=payload.longitude,
        preferred_date=payload.preferred_date,
        preferred_time_slot=payload.preferred_time_slot.strip(),
        priority=payload.priority,
        status="pending",
        validation_status="pending",
        weight_verification_status="not_recorded",
    )
    db.add(pickup)
    db.flush()

    item = Item(
        pickup_request_id=pickup.id,
        qr_id=generate_qr_id(),
        category=pickup.category,
        item_name=pickup.item_name,
        quantity=pickup.quantity,
        passport_status="pending",
    )
    db.add(item)

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=None,
        to_status="pending",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason="Pickup request submitted by customer.",
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="pickup_created",
        entity_type="pickup_request",
        entity_id=pickup.id,
        details={"request_code": pickup.request_code, "category": pickup.category, "city": pickup.city},
    )
    db.commit()
    db.refresh(pickup)

    # Queue persistent job for automated validation + smart collector assignment
    with system_task_db(db) as sys_db:
        enqueue_job(
            sys_db,
            job_type="validate_and_assign_pickup",
            idempotency_key=f"validate_assign:{pickup.id}",
            payload={
                "pickup_request_id": pickup.id,
                "image_predicted_label": payload.image_predicted_label,
                "image_confidence": payload.image_confidence,
            },
        )
        if process_immediately:
            drain_queue(sys_db, max_jobs=5)

    if process_immediately:
        db.refresh(pickup)

    return PickupResponse.model_validate(pickup)


@router.get("")
def list_pickups(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    paginated: bool = Query(default=False),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int | None = Query(default=None, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PickupRequest).options(joinedload(PickupRequest.items))
    if current_user.role == "customer":
        query = query.filter(PickupRequest.customer_id == current_user.id)
    elif current_user.role == "collector":
        ids = [
            a.pickup_request_id
            for a in db.query(Assignment).filter(Assignment.collector_id == current_user.id).all()
        ]
        query = query.filter(PickupRequest.id.in_(ids)) if ids else query.filter(PickupRequest.id == "__none__")
    elif current_user.role == "recycler":
        if not current_user.recycler_profile:
            return (
                {"items": [], "page": page, "page_size": page_size, "total_records": 0, "total_pages": 0}
                if paginated
                else []
            )
        query = query.filter(PickupRequest.assigned_recycler_id == current_user.recycler_profile.id)

    def _serialize_pickups(rows: list[PickupRequest]) -> list[dict]:
        if not rows:
            return []
        pids = [p.id for p in rows]
        hmap = {
            str(h.pickup_request_id): h
            for h in db.query(Handover).filter(Handover.pickup_request_id.in_(pids)).all()
        }
        items_out = []
        for p in rows:
            data = PickupResponse.model_validate(p).model_dump()
            h = hmap.get(str(p.id))
            data["evidence_photo_url"] = h.evidence_photo_url if h else None
            data["gps_verified"] = bool(h.gps_verified) if h else False
            data["collection_distance_meters"] = h.verified_distance_meters if h else None
            items_out.append(data)
        return items_out

    ordered = query.order_by(PickupRequest.created_at.desc())
    if paginated:
        rows, total_records, total_pages = paginate_query(ordered, page=page, page_size=page_size)
        return {
            "items": _serialize_pickups(rows),
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
        }

    eff_limit = limit if limit is not None else 50
    eff_offset = offset if offset is not None else (page - 1) * page_size
    pickups = ordered.offset(eff_offset).limit(eff_limit).all()
    return _serialize_pickups(pickups)


@router.get("/{pickup_id}")
def get_pickup_detail(
    pickup_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pickup = (
        db.query(PickupRequest)
        .options(joinedload(PickupRequest.items))
        .filter(PickupRequest.id == pickup_id)
        .first()
    )
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    _ensure_pickup_access(db, pickup, current_user)

    history = (
        db.query(PickupStatusHistory)
        .filter(PickupStatusHistory.pickup_request_id == pickup.id)
        .order_by(PickupStatusHistory.created_at.asc())
        .all()
    )
    validations = (
        db.query(RequestValidationResult)
        .filter(RequestValidationResult.pickup_request_id == pickup.id)
        .order_by(RequestValidationResult.created_at.desc())
        .all()
    )
    return {
        **PickupResponse.model_validate(pickup).model_dump(),
        "status_history": [
            {
                "from_status": h.from_status,
                "to_status": h.to_status,
                "actor_role": h.actor_role,
                "reason": h.reason,
                "created_at": h.created_at,
            }
            for h in history
        ],
        "validation_results": [
            {
                "outcome": v.outcome,
                "checks_json": v.checks_json,
                "image_predicted_label": v.image_predicted_label,
                "image_confidence": v.image_confidence,
                "duplicate_image_detected": v.duplicate_image_detected,
                "duplicate_request_detected": v.duplicate_request_detected,
                "summary": v.summary,
                "created_at": v.created_at,
            }
            for v in validations
        ],
    }


@router.post("/{pickup_id}/cancel", response_model=PickupResponse)
def cancel_pickup(
    pickup_id: str,
    payload: PickupCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if current_user.role != "admin" and pickup.customer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the booking customer or an admin may cancel this request.")

    try:
        ensure_valid_transition(pickup.status, "cancelled")
    except Exception as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    old_status = pickup.status
    pickup.status = "cancelled"
    pickup.cancellation_reason = payload.reason
    for item in pickup.items:
        item.passport_status = "cancelled"

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old_status,
        to_status="cancelled",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=payload.reason,
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="pickup_cancelled",
        entity_type="pickup_request",
        entity_id=pickup.id,
        details={"reason": payload.reason},
    )
    db.commit()

    with system_task_db(db) as sys_db:
        sys_assignment = (
            sys_db.query(Assignment)
            .filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True))
            .first()
        )
        if sys_assignment:
            sys_assignment.status = "cancelled"
            sys_assignment.is_active = False
            if sys_assignment.collector_id:
                from app.models.entities import CollectorProfile

                prof = (
                    sys_db.query(CollectorProfile)
                    .filter(CollectorProfile.user_id == sys_assignment.collector_id)
                    .first()
                )
                if prof and prof.active_workload > 0:
                    prof.active_workload -= 1
            sys_db.commit()

    db.refresh(pickup)
    return PickupResponse.model_validate(pickup)
