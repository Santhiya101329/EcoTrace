"""All 20 EcoTrace SQLAlchemy ORM models.
Designed to be 100% compatible with both Supabase PostgreSQL and local SQLite.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


# 1. organizations
class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    org_type: Mapped[str] = mapped_column(String(40), nullable=False)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# 2. users
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    auth_user_id: Mapped[str | None] = mapped_column(String(36), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    role: Mapped[str] = mapped_column(String(30), default="customer", index=True, nullable=False)
    organization_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)

    collector_profile: Mapped["CollectorProfile | None"] = relationship(
        back_populates="user", uselist=False
    )
    recycler_profile: Mapped["RecyclerProfile | None"] = relationship(
        back_populates="user", uselist=False
    )


# 3. collector_profiles
class CollectorProfile(Base, TimestampMixin):
    __tablename__ = "collector_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    vehicle_type: Mapped[str] = mapped_column(String(60), default="ev_van", nullable=False)
    vehicle_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    service_city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    service_area_radius_km: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active_workload: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    current_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_location_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    check_in_interval_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="collector_profile")


# 4. recycler_profiles
class RecyclerProfile(Base, TimestampMixin):
    __tablename__ = "recycler_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    organization_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    facility_name: Mapped[str] = mapped_column(String(180), nullable=False)
    authorization_license_no: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    service_city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    accepted_categories: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="recycler_profile")


# 5. pickup_requests (NO mandatory customer estimated_weight field!)
class PickupRequest(Base, TimestampMixin):
    __tablename__ = "pickup_requests"
    __table_args__ = (
        CheckConstraint("quantity > 0 AND quantity <= 500", name="ck_pickup_quantity"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_pickup_lat"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_pickup_lng"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    request_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    item_name: Mapped[str] = mapped_column(String(180), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_hash: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    preferred_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    preferred_time_slot: Mapped[str] = mapped_column(String(40), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    validation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_recycler_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("recycler_profiles.id", ondelete="SET NULL"), nullable=True
    )
    actual_measured_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_verification_status: Mapped[str] = mapped_column(
        String(20), default="not_recorded", nullable=False
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list["Item"]] = relationship(back_populates="pickup_request")
    assignments: Mapped[list["Assignment"]] = relationship(back_populates="pickup_request")


# 6. items (E-Waste Passports)
class Item(Base, TimestampMixin):
    __tablename__ = "items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    qr_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    item_name: Mapped[str] = mapped_column(String(180), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    passport_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    actual_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    received_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pickup_request: Mapped["PickupRequest"] = relationship(back_populates="items")
    certificates: Mapped[list["Certificate"]] = relationship(back_populates="item")


# 7. assignments
class Assignment(Base, TimestampMixin):
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), default="offered", nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    assignment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    assignment_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_trip_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pickup_request: Mapped["PickupRequest"] = relationship(back_populates="assignments")


# 8. trip_locations
class TripLocation(Base):
    __tablename__ = "trip_locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    assignment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assignments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_to_pickup_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    within_geofence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 9. handovers
class Handover(Base, TimestampMixin):
    __tablename__ = "handovers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    assignment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    otp_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    otp_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    otp_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gps_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_distance_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    verified_accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    customer_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    collector_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    actual_measured_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_status: Mapped[str] = mapped_column(String(20), default="not_recorded", nullable=False)
    evidence_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 10. certificates
class Certificate(Base, TimestampMixin):
    __tablename__ = "certificates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), nullable=False
    )
    recycler_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("recycler_profiles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    certificate_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    file_url: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending_verification", index=True, nullable=False)
    processing_method: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    item: Mapped["Item"] = relationship(back_populates="certificates")


# 11. complaints
class Complaint(Base, TimestampMixin):
    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="SET NULL"), nullable=True
    )
    reporter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reporter_role: Mapped[str] = mapped_column(String(30), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    subject: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", index=True, nullable=False)
    assigned_admin_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 12. alerts
class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assignment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assignments.id", ondelete="SET NULL"), nullable=True
    )
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="high", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True, nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 13. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(40), default="info", nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    related_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    channel: Mapped[str] = mapped_column(String(20), default="in_app", nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(20), default="stored", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 14. bulk_pickup_groups
class BulkPickupGroup(Base, TimestampMixin):
    __tablename__ = "bulk_pickup_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    group_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    category_group: Mapped[str] = mapped_column(String(80), nullable=False)
    preferred_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    preferred_time_slot: Mapped[str] = mapped_column(String(40), nullable=False)
    distance_threshold_km: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    estimated_route_distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="suggested", nullable=False)
    assigned_collector_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    members: Mapped[list["BulkPickupGroupMember"]] = relationship(back_populates="group")


# 15. bulk_pickup_group_members
class BulkPickupGroupMember(Base):
    __tablename__ = "bulk_pickup_group_members"
    __table_args__ = (UniqueConstraint("pickup_request_id", name="uq_bulk_member_pickup"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bulk_pickup_groups.id", ondelete="CASCADE"), nullable=False
    )
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), nullable=False
    )
    stop_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    group: Mapped["BulkPickupGroup"] = relationship(back_populates="members")


# 16. pickup_status_history
class PickupStatusHistory(Base):
    __tablename__ = "pickup_status_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str | None] = mapped_column(String(30), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 17. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str | None] = mapped_column(String(30), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)


# 18. request_validation_results
class RequestValidationResult(Base):
    __tablename__ = "request_validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pickup_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pickup_requests.id", ondelete="CASCADE"), index=True, nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(30), nullable=False)
    checks_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    image_predicted_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    image_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    duplicate_image_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_request_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


# 19. background_jobs
class BackgroundJob(Base, TimestampMixin):
    __tablename__ = "background_jobs"
    __table_args__ = (Index("idx_bg_jobs_claim", "status", "run_after"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_type: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="queued", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 20. trusted_contacts
class TrustedContact(Base, TimestampMixin):
    __tablename__ = "trusted_contacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(60), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
