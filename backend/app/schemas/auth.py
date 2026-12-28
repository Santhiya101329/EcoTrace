"""Authentication & user profile schemas."""
from datetime import datetime
from uuid import UUID
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["customer", "collector", "recycler", "admin"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    # Public users can NEVER self-register as Admin or Authorized Recycler.
    requested_role: Literal["customer", "collector"] = "customer"
    service_city: Optional[str] = Field(default="Chennai", max_length=100)
    preferred_language: Literal["en", "ta"] = "en"


class AdminCreateRecyclerRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    facility_name: str = Field(min_length=2, max_length=180)
    authorization_license_no: str = Field(min_length=3, max_length=120)
    service_city: str = Field(default="Chennai", max_length=100)
    address: str = Field(min_length=4, max_length=400)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str] = None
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
    preferred_language: Optional[Literal["en", "ta"]] = None


class AdminUserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)
    role: Optional[RoleType] = None
    is_active: Optional[bool] = None
    is_approved: Optional[bool] = None
