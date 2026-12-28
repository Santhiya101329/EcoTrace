"""Bulk pickup grouping using Haversine proximity, category, city, and time slot."""
from collections import defaultdict
from datetime import date
from typing import List, Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import BulkPickupGroup, BulkPickupGroupMember, PickupRequest
from app.utils.crypto import generate_group_code
from app.utils.geo import haversine_km

COMPATIBLE_CATEGORY_GROUPS = {
    "laptop": "IT & Computing",
    "smartphone": "IT & Computing",
    "tablet": "IT & Computing",
    "networking gear": "IT & Computing",
    "monitor": "Displays & Screens",
    "television": "Displays & Screens",
    "printer": "Office Equipment",
    "battery": "Hazardous / Batteries",
    "cables & accessories": "Accessories & Small Parts",
    "small appliance": "Small Appliances",
}


def _category_group(category: str) -> str:
    return COMPATIBLE_CATEGORY_GROUPS.get(category.strip().lower(), "General E-Waste")


def generate_bulk_groups(
    db: Session,
    *,
    distance_threshold_km: Optional[float] = None,
    city: Optional[str] = None,
    preferred_date: Optional[date] = None,
) -> List[BulkPickupGroup]:
    threshold = distance_threshold_km or settings.bulk_group_distance_km

    # Find eligible ungrouped requests
    existing_member_ids = {
        row[0] for row in db.query(BulkPickupGroupMember.pickup_request_id).all()
    }
    query = db.query(PickupRequest).filter(
        PickupRequest.status.in_(["approved", "assignment_failed", "assigned"])
    )
    if city:
        query = query.filter(PickupRequest.city.ilike(city))
    if preferred_date:
        query = query.filter(PickupRequest.preferred_date == preferred_date)

    candidates = [p for p in query.all() if p.id not in existing_member_ids]

    buckets = defaultdict(list)
    for req in candidates:
        key = (
            req.city.strip().lower(),
            req.preferred_date,
            req.preferred_time_slot.strip().lower(),
            _category_group(req.category),
        )
        buckets[key].append(req)

    created_groups: List[BulkPickupGroup] = []

    for (_city_key, pdate, _slot_key, cat_group), items in buckets.items():
        if len(items) < 2:
            continue
        unvisited = list(items)
        while len(unvisited) >= 2:
            seed = unvisited.pop(0)
            cluster = [seed]
            remaining = []
            for other in unvisited:
                d = haversine_km(seed.latitude, seed.longitude, other.latitude, other.longitude)
                if d <= threshold:
                    cluster.append(other)
                else:
                    remaining.append(other)
            unvisited = remaining

            if len(cluster) >= 2:
                # Calculate simple sequential route distance
                route_km = 0.0
                for idx in range(1, len(cluster)):
                    route_km += haversine_km(
                        cluster[idx - 1].latitude,
                        cluster[idx - 1].longitude,
                        cluster[idx].latitude,
                        cluster[idx].longitude,
                    )

                group = BulkPickupGroup(
                    group_code=generate_group_code(),
                    city=seed.city,
                    category_group=cat_group,
                    preferred_date=pdate,
                    preferred_time_slot=seed.preferred_time_slot,
                    distance_threshold_km=threshold,
                    estimated_route_distance_km=round(route_km, 3),
                    total_quantity=sum(c.quantity for c in cluster),
                    status="suggested",
                )
                db.add(group)
                db.flush()

                for order, member_req in enumerate(cluster, start=1):
                    db.add(
                        BulkPickupGroupMember(
                            group_id=group.id,
                            pickup_request_id=member_req.id,
                            stop_order=order,
                        )
                    )
                created_groups.append(group)

    db.commit()
    for g in created_groups:
        db.refresh(g)
    return created_groups
