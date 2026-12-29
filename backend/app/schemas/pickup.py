"""Pickup request & validation schemas.
IMPORTANT: Customer booking NEVER includes an estimated-weight field.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PickupCreateRequest(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    item_name: str = Field(min_length=2, max_length=180)
    quantity: int = Field(gt=0, le=500)
    description: Optional[str] = Field(default=None, max_length=1000)
    photo_url: Optional[str] = Field(default=None, max_length=500)
    photo_hash: Optional[str] = Field(default=None, max_length=128)
    image_predicted_label: Optional[str] = Field(default=None, max_length=120)
    image_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    address_line: str = Field(min_length=6, max_length=500)
    city: str = Field(min_length=2, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    preferred_date: date
    preferred_time_slot: str = Field(min_length=3, max_length=40)
    priority: Literal["low", "normal", "high", "bulk"] = "normal"


class PickupCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=400)


class AdminRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Rejection reason must be at least 3 characters.")
        return cleaned


class AdminManualAssignRequest(BaseModel):
    collector_id: Optional[str] = None
    reason: Optional[str] = Field(
        default="Manual admin assignment",
        max_length=300
    )


class ValidationResultResponse(BaseModel):
    outcome: str
    checks_json: Dict[str, Any]
    image_predicted_label: Optional[str] = None
    image_confidence: Optional[float] = None
    duplicate_image_detected: bool
    duplicate_request_detected: bool
    summary: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ItemSummaryResponse(BaseModel):
    id: UUID
    qr_id: str
    category: str
    item_name: str
    quantity: int
    passport_status: str
    actual_weight_kg: Optional[float] = None
    weight_verified: bool
    received_quantity: Optional[int] = None
    processing_notes: Optional[str] = None

    model_config = {"from_attributes": True}


class StatusHistoryResponse(BaseModel):
    from_status: Optional[str] = None
    to_status: str
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PickupResponse(BaseModel):
    id: UUID
    request_code: str
    customer_id: UUID
    category: str
    item_name: str
    quantity: int
    description: Optional[str] = None
    photo_url: Optional[str] = None
    address_line: str
    city: str
    postal_code: Optional[str] = None
    latitude: float
    longitude: float
    preferred_date: date
    preferred_time_slot: str
    priority: str
    status: str
    validation_status: str
    validation_notes: Optional[str] = None
    assigned_recycler_id: Optional[UUID] = None
    actual_measured_weight_kg: Optional[float] = None
    weight_verification_status: str
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[ItemSummaryResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
