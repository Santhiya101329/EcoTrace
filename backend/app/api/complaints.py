"""Two-way complaint management routes."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import Complaint, User
from app.repositories.audit_repo import record_audit_log
from app.schemas.operations import ComplaintCreateRequest, ComplaintUpdateRequest
from app.services.notification_service import create_notification
from app.utils.pagination import paginate_query

router = APIRouter(tags=["Complaints"])


@router.post("/complaints", status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = Complaint(
        pickup_request_id=payload.pickup_request_id,
        reporter_id=current_user.id,
        reporter_role=current_user.role if current_user.role in ("customer", "collector", "recycler") else "customer",
        category=payload.category,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        evidence_url=payload.evidence_url,
        status="open",
    )
    db.add(complaint)
    db.flush()
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="complaint_created",
        entity_type="complaint",
        entity_id=complaint.id,
        details={"category": complaint.category},
    )
    db.commit()
    db.refresh(complaint)
    return {
        "id": complaint.id,
        "status": complaint.status,
        "subject": complaint.subject,
        "category": complaint.category,
        "created_at": complaint.created_at,
    }


@router.get("/complaints")
def list_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    paginated: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Complaint)
    if current_user.role != "admin":
        query = query.filter(Complaint.reporter_id == current_user.id)
    ordered = query.order_by(Complaint.created_at.desc())

    def _serialize(c: Complaint):
        return {
            "id": c.id,
            "pickup_request_id": c.pickup_request_id,
            "reporter_id": c.reporter_id,
            "reporter_role": c.reporter_role,
            "category": c.category,
            "subject": c.subject,
            "description": c.description,
            "status": c.status,
            "resolution_notes": c.resolution_notes,
            "resolved_at": c.resolved_at,
            "created_at": c.created_at,
        }

    if paginated:
        rows, total_records, total_pages = paginate_query(ordered, page=page, page_size=page_size)
        return {
            "items": [_serialize(c) for c in rows],
            "page": page,
            "page_size": page_size,
            "total_records": total_records,
            "total_pages": total_pages,
        }

    rows = ordered.offset((page - 1) * page_size).limit(page_size).all()
    return [_serialize(c) for c in rows]


@router.patch("/admin/complaints/{complaint_id}")
def admin_update_complaint(
    complaint_id: str,
    payload: ComplaintUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")

    complaint.status = payload.status
    complaint.assigned_admin_id = current_user.id
    if payload.resolution_notes is not None:
        complaint.resolution_notes = payload.resolution_notes
    if payload.status in ("resolved", "rejected"):
        complaint.resolved_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action=f"complaint_{payload.status}",
        entity_type="complaint",
        entity_id=complaint.id,
        details={"resolution_notes": payload.resolution_notes},
    )
    create_notification(
        db,
        user_id=complaint.reporter_id,
        title=f"Complaint updated: {complaint.subject}",
        body=f"Status is now '{complaint.status}'. {payload.resolution_notes or ''}".strip(),
        notification_type="complaint",
        related_entity_type="complaint",
        related_entity_id=complaint.id,
    )
    db.commit()
    return {
        "id": complaint.id,
        "status": complaint.status,
        "resolution_notes": complaint.resolution_notes,
        "resolved_at": complaint.resolved_at,
    }
