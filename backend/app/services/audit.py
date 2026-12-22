from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.models.audit import AuditLog


def snapshot(obj: Any, fields: list[str]) -> dict:
    data: dict = {}
    for field in fields:
        value = getattr(obj, field, None)
        data[field] = str(value) if isinstance(value, uuid.UUID) else value
    return data


def record_audit(    db: Session,
    ctx: RequestContext,
    *,
    action: str,
    entity_type: str,
    entity_id: str | uuid.UUID | None = None,
    before: dict | None = None,
    after: dict | None = None,
    description: str | None = None,
    company_id: uuid.UUID | None = None,
) -> AuditLog:
    from fastapi.encoders import jsonable_encoder

    log = AuditLog(
        company_id=company_id if company_id is not None else ctx.company_id,
        actor_user_id=ctx.user.id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        before=jsonable_encoder(before) if before is not None else None,
        after=jsonable_encoder(after) if after is not None else None,
        ip_address=ctx.ip_address,
        user_agent=(ctx.user_agent or "")[:400] or None,
        request_id=ctx.request_id,
        description=description,
    )
    db.add(log)
    return log


def list_audit_logs(
    db: Session,
    company_id,
    *,
    page: int,
    page_size: int,
    action: str | None = None,
    entity_type: str | None = None,
    actor_user_id=None,
):
    from sqlalchemy import func, select

    stmt = select(AuditLog).where(AuditLog.company_id == company_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if actor_user_id:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return list(rows), int(total)
