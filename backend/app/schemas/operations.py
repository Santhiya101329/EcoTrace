"""Collector, recycler, verification, complaint, safety, bulk, impact, and AI schemas."""
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# Collector & Assignment
class AssignmentActionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=400)


class LocationUpdateRequest(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    accuracy_meters: float = Field(ge=0.0, le=5000.0)


class HandoverCompleteRequest(BaseModel):
    collector_confirmed: bool = True
    customer_confirmed: bool = True
    actual_measured_weight_kg: Optional[float] = Field(default=None, gt=0.0, le=5000.0)
    evidence_photo_url: Optional[str] = Field(default=None, max_length=500)


class AssignmentResponse(BaseModel):
    id: str
    pickup_request_id: str
    collector_id: str
    status: str
    distance_km: Optional[float] = None
    assignment_score: Optional[float] = None
    assignment_reason: Optional[str] = None
    attempt_number: int
    is_active: bool
    offered_at: datetime
    started_trip_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    pickup: Optional[Dict[str, Any]] = None
    navigation_url: Optional[str] = None


# Handover / OTP
class OtpVerifyRequest(BaseModel):
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    customer_confirmed: bool = True


# Recycler & Certificate
class RecyclerReceiveRequest(BaseModel):
    received_quantity: int = Field(gt=0, le=500)
    actual_measured_weight_kg: Optional[float] = Field(default=None, gt=0.0, le=5000.0)
    notes: Optional[str] = Field(default=None, max_length=500)


class RecyclerProcessingRequest(BaseModel):
    processing_notes: str = Field(min_length=5, max_length=1000)
    actual_measured_weight_kg: Optional[float] = Field(default=None, gt=0.0, le=5000.0)


class CertificateCreateRequest(BaseModel):
    file_url: str = Field(min_length=3, max_length=500)
    file_name: str = Field(min_length=2, max_length=255)
    processing_method: Optional[str] = Field(default="Authorized Material Recovery", max_length=120)


class CertificateVerifyRequest(BaseModel):
    decision: Literal["verified", "rejected"]
    verification_notes: Optional[str] = Field(default=None, max_length=500)


# Complaints
class ComplaintCreateRequest(BaseModel):
    pickup_request_id: Optional[str] = None
    category: str = Field(min_length=2, max_length=80)
    subject: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=8, max_length=1500)
    evidence_url: Optional[str] = Field(default=None, max_length=500)


class ComplaintUpdateRequest(BaseModel):
    status: Literal["open", "under_review", "resolved", "rejected"]
    resolution_notes: Optional[str] = Field(default=None, max_length=1000)


# Safety
class SosAlertRequest(BaseModel):
    assignment_id: Optional[str] = None
    message: str = Field(default="Collector triggered SOS emergency alert", max_length=500)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)


class CheckInRequest(BaseModel):
    assignment_id: Optional[str] = None
    note: Optional[str] = Field(default="Routine safety check-in OK", max_length=300)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)


class TrustedContactCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    relationship: Optional[str] = Field(default=None, max_length=60)
    phone: str = Field(min_length=6, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    is_primary: bool = False


class AlertResolveRequest(BaseModel):
    resolution_notes: str = Field(min_length=3, max_length=600)


# Bulk Pickup Grouping
class BulkGenerateRequest(BaseModel):
    distance_threshold_km: float = Field(default=2.0, gt=0.1, le=25.0)
    city: Optional[str] = None
    preferred_date: Optional[date] = None


class BulkApproveRequest(BaseModel):
    collector_id: Optional[str] = None


# AI Chatbot & Voice
class AiChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message content cannot be blank.")
        return cleaned


class AiChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "ta"] = "en"
    history: List[AiChatMessage] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class AiVoiceQueryRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "ta"] = "en"
    history: List[AiChatMessage] = Field(default_factory=list, max_length=12)

    @field_validator("transcript")
    @classmethod
    def strip_transcript(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Voice transcript cannot be empty.")
        return cleaned


class AiSuggestedAction(BaseModel):
    type: Literal["navigate", "confirm_required"]
    label: str
    target: str
    requires_confirmation: bool = False


class AiChatResponse(BaseModel):
    reply: str
    provider: str
    model: Optional[str] = None
    language: str
    role_context: str
    suggested_actions: List[AiSuggestedAction] = []
    live_data_used: bool = False
    disclaimer: Optional[str] = None
    error_type: Optional[str] = None
