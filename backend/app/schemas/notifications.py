from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class NotificationOut(ORMModel):
    id: UUID
    company_id: UUID
    user_id: UUID
    type: str
    title: str
    body: str | None
    data: dict
    read_at: datetime | None
    created_at: datetime


class NotificationReadRequest(BaseModel):
    ids: list[UUID] | None = None


class NotificationPreferenceIn(BaseModel):
    event_type: str = Field(min_length=2, max_length=60)
    channel: str = Field("in_app", pattern="^(in_app|email|sms)$")
    enabled: bool = True


class NotificationPreferenceOut(ORMModel):
    id: UUID
    event_type: str
    channel: str
    enabled: bool
