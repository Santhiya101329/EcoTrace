"""Admin-only bulk pickup grouping routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.entities import BulkPickupGroup, BulkPickupGroupMember, PickupRequest, User
from app.repositories.audit_repo import record_audit_log
from app.schemas.operations import BulkApproveRequest, BulkGenerateRequest
from app.services.bulk_service import generate_bulk_groups

router = APIRouter(prefix="/admin/bulk-groups", tags=["Bulk Pickup"])


@router.get("")
def list_bulk_groups(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    groups = db.query(BulkPickupGroup).order_by(BulkPickupGroup.created_at.desc()).all()
    output = []
    for g in groups:
        members = (
            db.query(BulkPickupGroupMember)
            .filter(BulkPickupGroupMember.group_id == g.id)
            .order_by(BulkPickupGroupMember.stop_order.asc())
            .all()
        )
        member_details = []
        for m in members:
            p = db.query(PickupRequest).filter(PickupRequest.id == m.pickup_request_id).first()
            if p:
                member_details.append(
                    {
                        "stop_order": m.stop_order,
                        "pickup_request_id": p.id,
                        "request_code": p.request_code,
                        "category": p.category,
                        "item_name": p.item_name,
                        "quantity": p.quantity,
                        "city": p.city,
                    }
                )
        output.append(
            {
                "id": g.id,
                "group_code": g.group_code,
                "city": g.city,
                "category_group": g.category_group,
                "preferred_date": str(g.preferred_date),
                "preferred_time_slot": g.preferred_time_slot,
                "distance_threshold_km": g.distance_threshold_km,
                "estimated_route_distance_km": g.estimated_route_distance_km,
                "total_quantity": g.total_quantity,
                "status": g.status,
                "assigned_collector_id": g.assigned_collector_id,
                "members": member_details,
            }
        )
    return output


@router.post("/generate")
def generate_groups(
    payload: BulkGenerateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    created = generate_bulk_groups(
        db,
        distance_threshold_km=payload.distance_threshold_km,
        city=payload.city,
        preferred_date=payload.preferred_date,
    )
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="bulk_groups_generated",
        entity_type="bulk_pickup_group",
        details={"created_count": len(created), "threshold_km": payload.distance_threshold_km},
    )
    db.commit()
    return {"created_count": len(created), "group_codes": [g.group_code for g in created]}


@router.post("/{group_id}/approve")
def approve_bulk_group(
    group_id: str,
    payload: BulkApproveRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    group = db.query(BulkPickupGroup).filter(BulkPickupGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Bulk group not found.")
    group.status = "approved"
    group.approved_by = current_user.id
    if payload.collector_id:
        group.assigned_collector_id = payload.collector_id
        group.status = "assigned"
    record_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="bulk_group_approved",
        entity_type="bulk_pickup_group",
        entity_id=group.id,
        details={"collector_id": payload.collector_id},
    )
    db.commit()
    return {"id": group.id, "status": group.status, "assigned_collector_id": group.assigned_collector_id}
