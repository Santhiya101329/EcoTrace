"""Authentication & user profile schemas."""
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, field_validator

RoleType = Literal["customer", "collector", "recycler", "admin"]


def _clean_optional_city(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) < 2:
        raise ValueError("City name must be at least 2 characters.")
    return cleaned


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    # Public users can NEVER self-register as Admin or Authorized Recycler.
    requested_role: Literal["customer", "collector"] = "customer"
    city: Optional[str] = Field(default=None, max_length=100)
    service_city: Optional[str] = Field(default=None, max_length=100)
    preferred_language: Literal["en", "ta"] = "en"

    @field_validator("city", "service_city")
    @classmethod
    def validate_city_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_city(v)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class AdminBootstrapRequest(BaseModel):
    model_config = {"extra": "forbid"}

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    city: Optional[str] = Field(default=None, max_length=100)

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_city(v)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class AdminCreateRecyclerRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    facility_name: str = Field(min_length=2, max_length=180)
    authorization_license_no: str = Field(min_length=3, max_length=120)
    service_city: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=4, max_length=400)

    @field_validator("service_city")
    @classmethod
    def validate_service_city(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Service city must be at least 2 characters.")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str] = None
    city: Optional[str] = None
    role: RoleType
    is_active: bool
    is_approved: bool
    preferred_language: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    city: Optional[str] = Field(default=None, max_length=100)
    preferred_language: Optional[Literal["en", "ta"]] = None

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_city(v)


class AdminUserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    city: Optional[str] = Field(default=None, max_length=100)
    role: Optional[RoleType] = None
    is_active: Optional[bool] = None
    is_approved: Optional[bool] = None

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_city(v)
