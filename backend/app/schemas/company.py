from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import IdResponse, ORMModel


# ---------- Company ----------
class CompanyOut(ORMModel):
    id: UUID
    name: str
    slug: str
    status: str
    subscription_plan: str
    timezone: str
    currency: str
    contact_email: str | None
    contact_phone: str | None
    address: str | None
    logo_path: str | None
    settings: dict
    created_at: datetime


class CompanyUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=180)
    timezone: str | None = Field(None, max_length=64)
    currency: str | None = Field(None, min_length=3, max_length=3)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(None, max_length=40)
    address: str | None = None
    settings: dict | None = None


class PlatformCompanyUpdate(BaseModel):
    status: str | None = Field(None, pattern="^(active|suspended|trial|archived)$")
    subscription_plan: str | None = Field(None, max_length=50)


# ---------- Users & roles ----------
class UserOut(ORMModel):
    id: UUID
    email: EmailStr
    full_name: str
    phone: str | None
    is_active: bool
    is_superadmin: bool
    last_login_at: datetime | None
    created_at: datetime


class UserInvite(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=180)
    phone: str | None = None
    role_codes: list[str] = Field(default_factory=lambda: ["dispatcher"])


class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=180)
    phone: str | None = None
    is_active: bool | None = None
    role_codes: list[str] | None = None


class MembershipOut(ORMModel):
    id: UUID
    user_id: UUID
    status: str
    is_owner: bool
    job_title: str | None
    created_at: datetime
    user: UserOut
    roles: list["RoleOut"]


class RoleOut(ORMModel):
    id: UUID
    code: str
    name: str
    description: str | None
    is_system: bool
    company_id: UUID | None


class RoleWithPermissions(RoleOut):
    permissions: list[str]


class PermissionOut(ORMModel):
    id: UUID
    code: str
    description: str | None


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60, pattern="^[a-z0-9_]+$")
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    permission_codes: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    description: str | None = None
    permission_codes: list[str] | None = None


class InviteResult(IdResponse):
    activation_token: str | None = None
    email_sent: bool = False


# ---------- Dashboard ----------
class DashboardKpis(BaseModel):
    total_vehicles: int
    active_vehicles: int
    available_vehicles: int
    vehicles_under_maintenance: int
    total_drivers: int
    active_trips: int
    pending_deliveries: int
    completed_deliveries: int
    monthly_expenses: float
    fleet_utilization: float


class DashboardResponse(BaseModel):
    kpis: DashboardKpis
    shipment_trend: list[dict]
    delivery_success_rate: float
    fleet_utilization_by_status: list[dict]
    fuel_consumption: list[dict]
    monthly_expenses: list[dict]
    driver_performance: list[dict]
    recent_shipments: list[dict]
    active_trips: list[dict]
    upcoming_maintenance: list[dict]
    expiring_documents: list[dict]
    recent_notifications: list[dict]
    fleet_map: list[dict]


class ReportQuery(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
    vehicle_id: UUID | None = None
    driver_id: UUID | None = None
