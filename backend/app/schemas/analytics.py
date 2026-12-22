from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class ReportTable(BaseModel):
    report: str
    date_from: date | None = None
    date_to: date | None = None
    summary: dict
    rows: list[dict]


class AuditLogOut(BaseModel):
    id: str
    action: str
    entity_type: str
    entity_id: str | None
    actor_user_id: str | None
    description: str | None
    request_id: str | None
    created_at: str
