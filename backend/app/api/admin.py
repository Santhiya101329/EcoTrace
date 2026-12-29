"""Admin operations, queue monitoring, exception handling, certificate verification, and audit logs."""
from collections import Counter
from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.entities import (
    Alert,
    Assignment,
    AuditLog,
    BackgroundJob,
    Certificate,
    CollectorProfile,
    Complaint,
    Handover,
    Item,
    PickupRequest,
    PickupStatusHistory,
    RecyclerProfile,
    User,
)
from app.core.security import hash_password
from app.repositories.audit_repo import record_audit_log, record_status_change
from app.schemas.auth import AdminCreateRecyclerRequest, AdminUserUpdateRequest
from app.schemas.operations import CertificateVerifyRequest
from app.schemas.pickup import AdminManualAssignRequest, AdminRejectRequest
from app.services.assignment_engine import auto_assign_collector
from app.services.job_queue import drain_queue
from app.services.notification_service import create_notification
from app.utils.json_safe import as_str_id
from app.utils.pagination import paginate_query

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard")
def admin_dashboard(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    role_counts = dict(
        db.query(User.role, func.count(User.id)).group_by(User.role).all()
    )
    total_customers = int(role_counts.get("customer", 0))
    total_collectors = int(role_counts.get("collector", 0))
    total_recyclers = int(role_counts.get("recycler", 0))

    pending_collector_approvals = (
        db.query(func.count(User.id))
        .filter(User.role == "collector", User.is_approved.is_(False))
        .scalar()
        or 0
    )
    pending_recycler_approvals = (
        db.query(func.count(RecyclerProfile.id))
        .filter(RecyclerProfile.is_authorized.is_(False))
        .scalar()
        or 0
    )

    pickup_status_counts = dict(
        db.query(PickupRequest.status, func.count(PickupRequest.id))
        .group_by(PickupRequest.status)
        .all()
    )
    total_pickups = sum(int(v) for v in pickup_status_counts.values())
    pending_requests = int(
        pickup_status_counts.get("pending", 0) + pickup_status_counts.get("needs_review", 0)
    )
    active_pickups = int(
        sum(pickup_status_counts.get(s, 0) for s in ("approved", "assigned", "on_the_way", "collected"))
    )
    completed_pickups = int(
        sum(pickup_status_counts.get(s, 0) for s in ("collected", "received", "processed"))
    )
    items_processed = int(pickup_status_counts.get("processed", 0))
    unassigned_count = int(
        pickup_status_counts.get("approved", 0) + pickup_status_counts.get("assignment_failed", 0)
    )

    open_complaints = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.status.in_(["open", "under_review"]))
        .scalar()
        or 0
    )
    open_alerts = (
        db.query(func.count(Alert.id)).filter(Alert.status == "open").scalar() or 0
    )
    pending_certs = (
        db.query(func.count(Certificate.id))
        .filter(Certificate.status == "pending_verification")
        .scalar()
        or 0
    )

    total_ewaste_collected_kg = (
        db.query(func.coalesce(func.sum(PickupRequest.actual_measured_weight_kg), 0.0))
        .filter(
            PickupRequest.status.in_(["collected", "received", "processed"]),
            PickupRequest.actual_measured_weight_kg.isnot(None),
        )
        .scalar()
        or 0.0
    )

    recent_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(8).all()
    actor_ids = {as_str_id(l.actor_id) for l in recent_logs if l.actor_id}
    actors_by_id = (
        {as_str_id(u.id): u for u in db.query(User).filter(User.id.in_(actor_ids)).all()}
        if actor_ids
        else {}
    )
    recent_activity = [
        {
            "id": l.id,
            "action": l.action,
            "actor_role": l.actor_role or "system",
            "actor_email": actors_by_id[as_str_id(l.actor_id)].email
            if as_str_id(l.actor_id) in actors_by_id
            else None,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "created_at": l.created_at,
        }
        for l in recent_logs
    ]

    job_status_counts = dict(
        db.query(BackgroundJob.status, func.count(BackgroundJob.id))
        .group_by(BackgroundJob.status)
        .all()
    )
    queue_stats = {
        "queued": int(job_status_counts.get("queued", 0)),
        "processing": int(job_status_counts.get("processing", 0)),
        "completed": int(job_status_counts.get("completed", 0)),
        "failed": int(job_status_counts.get("failed", 0)),
        "needs_review": int(pickup_status_counts.get("needs_review", 0)),
    }

    return {
        "total_customers": total_customers,
        "total_collectors": total_collectors,
        "total_recyclers": total_recyclers,
        "pending_collector_approvals": int(pending_collector_approvals),
        "pending_recycler_approvals": int(pending_recycler_approvals),
        "total_pickups": total_pickups,
        "pending_requests": pending_requests,
        "active_pickups": active_pickups,
        "completed_pickups": completed_pickups,
        "open_complaints": int(open_complaints),
        "items_processed": items_processed,
        "unassigned_requests": unassigned_count,
        "open_safety_alerts": int(open_alerts),
        "pending_certificates": int(pending_certs),
        "total_ewaste_collected_kg": round(float(total_ewaste_collected_kg), 2),
        "recent_activity": recent_activity,
        "queue_stats": queue_stats,
    }


@router.post("/queue/drain")
def admin_drain_queue(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    processed = drain_queue(db, max_jobs=100)
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="queue_drained",
        entity_type="background_job",
        details={"processed": processed},
    )
    db.commit()
    return {"processed_jobs": processed}


@router.get("/requests")
def admin_list_requests(
    status: str | None = None,
    search: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    paginated: bool = Query(default=False),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int | None = Query(default=None, ge=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(PickupRequest).options(joinedload(PickupRequest.items))
    if status and status.strip():
        query = query.filter(PickupRequest.status == status.strip())
    if date_from is not None:
        query = query.filter(PickupRequest.preferred_date >= date_from)
    if date_to is not None:
        query = query.filter(PickupRequest.preferred_date <= date_to)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.outerjoin(User, User.id == PickupRequest.customer_id).filter(
            or_(
                PickupRequest.request_code.ilike(term),
                PickupRequest.item_name.ilike(term),
                PickupRequest.category.ilike(term),
                PickupRequest.city.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
            )
        )
    ordered = query.order_by(PickupRequest.created_at.desc())

    def _enrich(rows: list[PickupRequest]):
        if not rows:
            return []
        cust_ids = {as_str_id(p.customer_id) for p in rows if p.customer_id}
        pickup_ids = [p.id for p in rows]
        customers = (
            {as_str_id(u.id): u for u in db.query(User).filter(User.id.in_(cust_ids)).all()}
            if cust_ids
            else {}
        )
        active_asgs = (
            db.query(Assignment)
            .filter(Assignment.pickup_request_id.in_(pickup_ids), Assignment.is_active.is_(True))
            .all()
        )
        asg_by_pickup = {as_str_id(a.pickup_request_id): a for a in active_asgs}
        col_ids = {as_str_id(a.collector_id) for a in active_asgs if a.collector_id}
        collectors = (
            {as_str_id(u.id): u for u in db.query(User).filter(User.id.in_(col_ids)).all()}
            if col_ids
            else {}
        )
        handovers = (
            db.query(Handover).filter(Handover.pickup_request_id.in_(pickup_ids)).all()
            if pickup_ids
            else []
        )
        handover_by_pickup = {as_str_id(h.pickup_request_id): h for h in handovers}
        out = []
        for p in rows:
            pid = as_str_id(p.id)
            cid = as_str_id(p.customer_id)
            cust = customers.get(cid)
            asg = asg_by_pickup.get(pid)
            col = collectors.get(as_str_id(asg.collector_id)) if asg else None
            hnd = handover_by_pickup.get(pid)
            out.append(
                {
                    "id": p.id,
                    "request_code": p.request_code,
                    "customer_id": p.customer_id,
                    "customer_name": cust.full_name if cust else None,
                    "customer_email": cust.email if cust else None,
                    "assigned_collector_id": asg.collector_id if asg else None,
                    "assigned_collector_name": col.full_name if col else None,
                    "assignment_status": asg.status if asg else None,
                    "category": p.category,
                    "item_name": p.item_name,
                    "quantity": p.quantity,
                    "photo_url": p.photo_url,
                    "evidence_photo_url": hnd.evidence_photo_url if hnd else None,
                    "gps_verified": bool(hnd.gps_verified) if hnd else False,
                    "collection_distance_meters": hnd.verified_distance_meters if hnd else None,
                    "collection_accuracy_meters": hnd.verified_accuracy_meters if hnd else None,
                    "city": p.city,
                    "address_line": p.address_line,
                    "preferred_date": str(p.preferred_date),
                    "preferred_time_slot": p.preferred_time_slot,
                    "status": p.status,
                    "validation_status": p.validation_status,
                    "validation_notes": p.validation_notes,
                    "actual_measured_weight_kg": p.actual_measured_weight_kg,
                    "weight_verification_status": p.weight_verification_status,
                    "qr_id": p.items[0].qr_id if p.items else None,
                    "created_at": p.created_at,
                }
            )
        return out

    if paginated:
        rows, total_records, total_pages = paginate_query(ordered, page=page, page_size=page_size)
        return {
            "items": _enrich(rows),
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
        }

    eff_limit = limit if limit is not None else 100
    eff_offset = offset if offset is not None else (page - 1) * page_size
    pickups = ordered.offset(eff_offset).limit(eff_limit).all()
    return _enrich(pickups)


@router.get("/pickups/{pickup_id}/history")
def admin_pickup_history(
    pickup_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    history = (
        db.query(PickupStatusHistory)
        .filter(PickupStatusHistory.pickup_request_id == pickup.id)
        .order_by(PickupStatusHistory.created_at.asc())
        .all()
    )
    return {
        "pickup_id": pickup.id,
        "request_code": pickup.request_code,
        "status": pickup.status,
        "history": [
            {
                "id": h.id,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "actor_role": h.actor_role,
                "reason": h.reason,
                "created_at": h.created_at,
            }
            for h in history
        ],
    }


@router.post("/pickups/{pickup_id}/approve")
def admin_approve_pickup(
    pickup_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if pickup.status not in ("pending", "needs_review", "assignment_failed"):
        raise HTTPException(status_code=409, detail=f"Cannot approve pickup in status '{pickup.status}'.")

    old = pickup.status
    pickup.status = "approved"
    pickup.validation_status = "valid"
    for item in pickup.items:
        item.passport_status = "approved"

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old,
        to_status="approved",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason="Approved manually by Admin after review.",
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="pickup_approved",
        entity_type="pickup_request",
        entity_id=pickup.id,
    )
    db.flush()

    assignment = auto_assign_collector(db, pickup, actor_id=current_user.id, actor_role=current_user.role)
    return {
        "id": pickup.id,
        "status": pickup.status,
        "assigned": assignment is not None,
        "assignment_id": assignment.id if assignment else None,
        "collector_id": assignment.collector_id if assignment else None,
        "message": (
            "Pickup approved and collector automatically assigned."
            if assignment is not None
            else "Pickup approved, but no eligible approved/available collector matched automatically. Use Assign to choose a collector manually."
        ),
    }


@router.post("/pickups/{pickup_id}/reject")
def admin_reject_pickup(
    pickup_id: str,
    payload: AdminRejectRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if pickup.status in ("collected", "received", "processed", "cancelled", "rejected"):
        raise HTTPException(status_code=409, detail=f"Cannot reject pickup in status '{pickup.status}'.")

    old = pickup.status
    pickup.status = "rejected"
    pickup.validation_status = "rejected"
    pickup.validation_notes = payload.reason
    for item in pickup.items:
        item.passport_status = "rejected"

    active_asg = (
        db.query(Assignment)
        .filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True))
        .first()
    )
    if active_asg:
        active_asg.is_active = False
        active_asg.status = "cancelled"
        if active_asg.collector_id:
            prof = (
                db.query(CollectorProfile)
                .filter(CollectorProfile.user_id == active_asg.collector_id)
                .first()
            )
            if prof and prof.active_workload > 0:
                prof.active_workload -= 1

    record_status_change(
        db,
        pickup_request_id=pickup.id,
        from_status=old,
        to_status="rejected",
        changed_by=current_user.id,
        actor_role=current_user.role,
        reason=payload.reason,
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="pickup_rejected",
        entity_type="pickup_request",
        entity_id=pickup.id,
        details={"reason": payload.reason},
    )
    create_notification(
        db,
        user_id=pickup.customer_id,
        title=f"Pickup request rejected: {pickup.request_code}",
        body=payload.reason,
        notification_type="status_update",
        related_entity_type="pickup_request",
        related_entity_id=pickup.id,
    )
    db.commit()
    return {"id": pickup.id, "status": "rejected", "reason": payload.reason}


@router.post("/pickups/{pickup_id}/assign")
def admin_assign_pickup(
    pickup_id: str,
    payload: AdminManualAssignRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pickup = db.query(PickupRequest).filter(PickupRequest.id == pickup_id).first()
    if not pickup:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if pickup.status not in ("approved", "assignment_failed", "assigned"):
        raise HTTPException(
            status_code=409,
            detail=f"Pickup must be approved, assignment_failed, or assigned to reassign (current: '{pickup.status}').",
        )

    # Support safe reassignment by retiring the previous active assignment first
    prev_active = (
        db.query(Assignment)
        .filter(Assignment.pickup_request_id == pickup.id, Assignment.is_active.is_(True))
        .first()
    )
    if prev_active:
        if prev_active.collector_id == payload.collector_id:
            return {
                "assignment_id": prev_active.id,
                "collector_id": prev_active.collector_id,
                "pickup_status": pickup.status,
                "reason": prev_active.assignment_reason,
            }
        prev_active.is_active = False
        prev_active.status = "cancelled"
        prev_prof = (
            db.query(CollectorProfile)
            .filter(CollectorProfile.user_id == prev_active.collector_id)
            .first()
        )
        if prev_prof and prev_prof.active_workload > 0:
            prev_prof.active_workload -= 1
        pickup.status = "approved"
        db.commit()

    assignment = auto_assign_collector(
        db,
        pickup,
        forced_collector_id=payload.collector_id,
        actor_id=current_user.id,
        actor_role=current_user.role,
        manual_reason=payload.reason,
    )
    if not assignment:
        raise HTTPException(status_code=409, detail="No eligible approved collector available or selected collector at capacity.")
    return {
        "assignment_id": assignment.id,
        "collector_id": assignment.collector_id,
        "pickup_status": pickup.status,
        "reason": assignment.assignment_reason,
    }


@router.get("/collectors")
def admin_list_collectors(
    is_approved: bool | None = None,
    search: str | None = None,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(CollectorProfile, User).join(User, User.id == CollectorProfile.user_id)
    if is_approved is not None:
        query = query.filter(User.is_approved.is_(is_approved))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                CollectorProfile.service_city.ilike(term),
            )
        )
    rows = query.order_by(User.created_at.desc()).all()
    return [
        {
            "user_id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "phone": u.phone,
            "is_approved": u.is_approved,
            "vehicle_type": c.vehicle_type,
            "vehicle_number": c.vehicle_number,
            "service_city": c.service_city,
            "is_available": c.is_available,
            "active_workload": c.active_workload,
            "max_capacity": c.max_capacity,
            "last_check_in_at": c.last_check_in_at,
            "rating": c.rating,
        }
        for c, u in rows
    ]


@router.post("/collectors/{collector_user_id}/approve")
def admin_approve_collector(
    collector_user_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(User.id == collector_user_id, User.role == "collector")
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="Collector account not found.")
    user.is_approved = True
    prof = db.query(CollectorProfile).filter(CollectorProfile.user_id == user.id).first()
    if prof:
        prof.is_available = True
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="collector_approved",
        entity_type="user",
        entity_id=user.id,
    )
    create_notification(
        db,
        user_id=user.id,
        title="Collector account approved",
        body="Your EcoTrace Collector application has been approved by Admin.",
        notification_type="account",
    )
    db.commit()
    return {"user_id": user.id, "is_approved": True}


@router.post("/collectors/{collector_user_id}/reject")
def admin_reject_collector(
    collector_user_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(User.id == collector_user_id, User.role == "collector")
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="Collector account not found.")
    user.is_approved = False
    prof = db.query(CollectorProfile).filter(CollectorProfile.user_id == user.id).first()
    if prof:
        prof.is_available = False
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="collector_rejected",
        entity_type="user",
        entity_id=user.id,
    )
    create_notification(
        db,
        user_id=user.id,
        title="Collector application status updated",
        body="Your EcoTrace Collector application is not approved for active pickups.",
        notification_type="account",
    )
    db.commit()
    return {"user_id": user.id, "is_approved": False}


@router.get("/recyclers")
def admin_list_recyclers(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(RecyclerProfile, User)
        .join(User, User.id == RecyclerProfile.user_id)
        .all()
    )
    return [
        {
            "id": r.id,
            "user_id": u.id,
            "facility_name": r.facility_name,
            "authorization_license_no": r.authorization_license_no,
            "service_city": r.service_city,
            "is_authorized": r.is_authorized,
            "user_approved": u.is_approved,
            "accepted_categories": r.accepted_categories,
        }
        for r, u in rows
    ]


@router.post("/recyclers", status_code=201)
def admin_create_recycler(
    payload: AdminCreateRecyclerRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")
    if (
        db.query(RecyclerProfile)
        .filter(RecyclerProfile.authorization_license_no == payload.authorization_license_no)
        .first()
    ):
        raise HTTPException(status_code=409, detail="Authorization license number already registered.")

    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        role="recycler",
        is_active=True,
        is_approved=True,
    )
    db.add(user)
    db.flush()

    rec = RecyclerProfile(
        user_id=user.id,
        facility_name=payload.facility_name.strip(),
        authorization_license_no=payload.authorization_license_no.strip(),
        service_city=payload.service_city.strip(),
        address=payload.address.strip(),
        accepted_categories=[],
        is_authorized=True,
    )
    db.add(rec)
    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="recycler_provisioned",
        entity_type="recycler_profile",
        entity_id=rec.id,
        details={"facility_name": rec.facility_name, "license": rec.authorization_license_no},
    )
    db.commit()
    return {"id": rec.id, "user_id": user.id, "facility_name": rec.facility_name, "is_authorized": True}


@router.post("/recyclers/{recycler_id}/authorize")
def admin_authorize_recycler(
    recycler_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rec = db.query(RecyclerProfile).filter(RecyclerProfile.id == recycler_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recycler profile not found.")
    rec.is_authorized = True
    user = db.query(User).filter(User.id == rec.user_id).first()
    if user:
        user.is_approved = True
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="recycler_authorized",
        entity_type="recycler_profile",
        entity_id=rec.id,
    )
    db.commit()
    return {"id": rec.id, "is_authorized": True}


@router.post("/recyclers/{recycler_id}/reject")
def admin_reject_recycler(
    recycler_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rec = db.query(RecyclerProfile).filter(RecyclerProfile.id == recycler_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recycler profile not found.")
    rec.is_authorized = False
    user = db.query(User).filter(User.id == rec.user_id).first()
    if user:
        user.is_approved = False
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="recycler_rejected",
        entity_type="recycler_profile",
        entity_id=rec.id,
    )
    db.commit()
    return {"id": rec.id, "is_authorized": False}


@router.get("/certificates")
def admin_list_certificates(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    certs = db.query(Certificate).order_by(Certificate.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "certificate_number": c.certificate_number,
            "item_id": c.item_id,
            "recycler_id": c.recycler_id,
            "file_name": c.file_name,
            "file_url": c.file_url,
            "status": c.status,
            "processing_method": c.processing_method,
            "verification_notes": c.verification_notes,
            "verified_at": c.verified_at,
            "created_at": c.created_at,
        }
        for c in certs
    ]


@router.post("/certificates/{cert_id}/verify")
def admin_verify_certificate(
    cert_id: str,
    payload: CertificateVerifyRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cert = db.query(Certificate).filter(Certificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")

    cert.status = payload.decision
    cert.verified_by = current_user.id
    cert.verification_notes = payload.verification_notes
    cert.verified_at = datetime.now(timezone.utc)

    item = db.query(Item).filter(Item.id == cert.item_id).first()
    if item:
        pickup = db.query(PickupRequest).filter(PickupRequest.id == item.pickup_request_id).first()
        if pickup:
            create_notification(
                db,
                user_id=pickup.customer_id,
                title=f"Certificate {payload.decision}: {pickup.request_code}",
                body=(
                    f"Recycling certificate {cert.certificate_number} has been {payload.decision} by EcoTrace Admin."
                ),
                notification_type="certificate",
                related_entity_type="certificate",
                related_entity_id=cert.id,
            )

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action=f"certificate_{payload.decision}",
        entity_type="certificate",
        entity_id=cert.id,
        details={"notes": payload.verification_notes},
    )
    db.commit()
    return {"id": cert.id, "status": cert.status, "verified_at": cert.verified_at}


@router.get("/users")
def admin_list_users(
    search: str | None = None,
    role: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    paginated: bool = Query(default=False),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int | None = Query(default=None, ge=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if role and role.strip():
        query = query.filter(User.role == role.strip().lower())
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.email.ilike(term),
                User.full_name.ilike(term),
                User.city.ilike(term),
            )
        )
    ordered = query.order_by(User.created_at.desc())

    def _serialize(u: User):
        return {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "phone": u.phone,
            "city": u.city,
            "role": u.role,
            "is_active": u.is_active,
            "is_approved": u.is_approved,
            "created_at": u.created_at,
        }

    if paginated:
        rows, total_records, total_pages = paginate_query(ordered, page=page, page_size=page_size)
        return {
            "items": [_serialize(u) for u in rows],
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
        }

    eff_limit = limit if limit is not None else 100
    eff_offset = offset if offset is not None else (page - 1) * page_size
    users = ordered.offset(eff_offset).limit(eff_limit).all()
    return [_serialize(u) for u in users]


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == current_user.id:
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail="Admin cannot deactivate their own active session.")
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(status_code=400, detail="Admin cannot demote their own active role.")

    changed_fields = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changed_fields["full_name"] = user.full_name
    if payload.phone is not None:
        user.phone = payload.phone.strip()
        changed_fields["phone"] = user.phone
    if payload.city is not None:
        user.city = payload.city.strip()
        changed_fields["city"] = user.city
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changed_fields["is_active"] = user.is_active
    if payload.is_approved is not None:
        user.is_approved = payload.is_approved
        changed_fields["is_approved"] = user.is_approved
    if payload.role is not None:
        user.role = payload.role
        changed_fields["role"] = user.role

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="user_updated_by_admin",
        entity_type="user",
        entity_id=user.id,
        details=changed_fields,
    )
    db.commit()
    db.refresh(user)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "city": user.city,
        "role": user.role,
        "is_active": user.is_active,
        "is_approved": user.is_approved,
    }


@router.post("/users/{user_id}/toggle-active")
def admin_toggle_user_active(
    user_id: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Admin cannot deactivate their own active session.")
    user.is_active = not user.is_active
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="user_active_toggled",
        entity_type="user",
        entity_id=user.id,
        details={"is_active": user.is_active},
    )
    db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.get("/audit-logs")
def admin_list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    paginated: bool = Query(default=False),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int | None = Query(default=None, ge=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ordered = db.query(AuditLog).order_by(AuditLog.created_at.desc())

    def _serialize_logs(rows: list[AuditLog]):
        actor_ids = {l.actor_id for l in rows if l.actor_id}
        actors = (
            {u.id: u for u in db.query(User).filter(User.id.in_(actor_ids)).all()}
            if actor_ids
            else {}
        )
        return [
            {
                "id": l.id,
                "actor_id": l.actor_id,
                "actor_email": actors[l.actor_id].email if l.actor_id in actors else None,
                "actor_name": actors[l.actor_id].full_name if l.actor_id in actors else None,
                "actor_role": l.actor_role,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details_json": l.details_json,
                "ip_address": l.ip_address,
                "created_at": l.created_at,
            }
            for l in rows
        ]

    if paginated:
        rows, total_records, total_pages = paginate_query(ordered, page=page, page_size=page_size)
        return {
            "items": _serialize_logs(rows),
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
        }

    eff_limit = limit if limit is not None else 100
    eff_offset = offset if offset is not None else (page - 1) * page_size
    logs = ordered.offset(eff_offset).limit(eff_limit).all()
    return _serialize_logs(logs)


@router.get("/analytics")
def admin_analytics(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Real DB-aggregated analytics for Admin Reports & Analytics using grouped SQL queries."""
    status_counts = {
        k: int(v)
        for k, v in db.query(PickupRequest.status, func.count(PickupRequest.id))
        .group_by(PickupRequest.status)
        .all()
    }
    role_counts = {
        k: int(v)
        for k, v in db.query(User.role, func.count(User.id)).group_by(User.role).all()
    }

    collectors = (
        db.query(CollectorProfile, User)
        .join(User, User.id == CollectorProfile.user_id)
        .all()
    )
    asg_rows = (
        db.query(Assignment.collector_id, Assignment.status, func.count(Assignment.id))
        .group_by(Assignment.collector_id, Assignment.status)
        .all()
    )
    total_asg_by_col: dict[str, int] = {}
    completed_by_col: dict[str, int] = {}
    for cid, st, cnt in asg_rows:
        c_key = as_str_id(cid)
        if not c_key:
            continue
        total_asg_by_col[c_key] = total_asg_by_col.get(c_key, 0) + int(cnt)
        if st == "completed":
            completed_by_col[c_key] = completed_by_col.get(c_key, 0) + int(cnt)

    collector_activity = [
        {
            "name": col_user.full_name,
            "city": prof.service_city,
            "active_workload": prof.active_workload,
            "completed_pickups": completed_by_col.get(as_str_id(col_user.id) or "", 0),
            "total_assignments": total_asg_by_col.get(as_str_id(col_user.id) or "", 0),
            "is_approved": col_user.is_approved,
        }
        for prof, col_user in collectors
    ]

    recyclers = db.query(RecyclerProfile).all()
    rec_pickup_rows = (
        db.query(PickupRequest.assigned_recycler_id, PickupRequest.status, func.count(PickupRequest.id))
        .filter(PickupRequest.assigned_recycler_id.isnot(None))
        .group_by(PickupRequest.assigned_recycler_id, PickupRequest.status)
        .all()
    )
    assigned_by_rec: dict[str, int] = {}
    processed_by_rec: dict[str, int] = {}
    for rid, st, cnt in rec_pickup_rows:
        r_key = as_str_id(rid)
        if not r_key:
            continue
        assigned_by_rec[r_key] = assigned_by_rec.get(r_key, 0) + int(cnt)
        if st == "processed":
            processed_by_rec[r_key] = processed_by_rec.get(r_key, 0) + int(cnt)

    certs_by_rec = {
        as_str_id(rid): int(cnt)
        for rid, cnt in db.query(Certificate.recycler_id, func.count(Certificate.id))
        .group_by(Certificate.recycler_id)
        .all()
        if rid
    }

    recycler_activity = [
        {
            "facility_name": rec.facility_name,
            "city": rec.service_city,
            "assigned_pickups": assigned_by_rec.get(as_str_id(rec.id) or "", 0),
            "processed_pickups": processed_by_rec.get(as_str_id(rec.id) or "", 0),
            "certificates_issued": certs_by_rec.get(as_str_id(rec.id) or "", 0),
            "is_authorized": rec.is_authorized,
        }
        for rec in recyclers
    ]

    return {
        "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items()],
        "role_distribution": [{"role": k, "count": v} for k, v in role_counts.items()],
        "collector_activity": collector_activity,
        "recycler_activity": recycler_activity,
    }
