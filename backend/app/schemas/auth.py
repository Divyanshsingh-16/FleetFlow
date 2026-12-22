from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


class CompanySummary(ORMModel):
    id: UUID
    name: str
    slug: str
    status: str
    subscription_plan: str
    currency: str
    timezone: str
    logo_path: str | None = None


class MembershipSummary(BaseModel):
    membership_id: UUID
    company: CompanySummary
    roles: list[str]
    status: str
    is_owner: bool


class UserSummary(ORMModel):
    id: UUID
    email: EmailStr
    full_name: str
    phone: str | None = None
    avatar_path: str | None = None
    is_active: bool
    is_superadmin: bool
    last_login_at: datetime | None = None
    created_at: datetime


class MeResponse(BaseModel):
    user: UserSummary
    memberships: list[MembershipSummary]
    active_company_id: UUID | None
    roles: list[str]
    permissions: list[str]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    company_id: UUID | None = None


class RegisterCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=180)
    admin_full_name: str = Field(min_length=2, max_length=180)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    phone: str | None = Field(None, max_length=40)
    currency: str = Field("USD", min_length=3, max_length=3)
    timezone: str = Field("UTC", max_length=64)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    company_id: UUID | None = None


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class SwitchCompanyRequest(BaseModel):
    company_id: UUID


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=200)


class ActivateAccountRequest(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)
