from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.analytics import AuditLogOut
from app.services.audit import list_audit_logs

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=Page[AuditLogOut])
def audit_logs(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    action: str | None = None, entity_type: str | None = None, actor_user_id: uuid.UUID | None = None,
    ctx: RequestContext = Depends(require_company("audit:read")), db: Session = Depends(get_db),
):
    rows, total = list_audit_logs(
        db, ctx.company_id, page=page, page_size=page_size,
        action=action, entity_type=entity_type, actor_user_id=actor_user_id,
    )
    items = [
        AuditLogOut(
            id=str(r.id), action=r.action, entity_type=r.entity_type, entity_id=r.entity_id,
            actor_user_id=str(r.actor_user_id) if r.actor_user_id else None,
            description=r.description, request_id=r.request_id, created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]
    return Page.create(items, total, PageParams(page, page_size))
