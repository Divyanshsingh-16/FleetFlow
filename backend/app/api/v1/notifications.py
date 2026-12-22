from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.core.pagination import Page, PageParams
from app.schemas.notifications import (
    NotificationOut,
    NotificationPreferenceIn,
    NotificationPreferenceOut,
    NotificationReadRequest,
)
from app.services.notification import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _service(ctx: RequestContext, db: Session) -> NotificationService:
    return NotificationService(db, ctx.require_company().id, ctx.user.id)


@router.get("", response_model=Page[NotificationOut])
def list_notifications(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), unread_only: bool = False,
    ctx: RequestContext = Depends(require_company("notifications:read")), db: Session = Depends(get_db),
):
    rows, total = _service(ctx, db).list(page=page, page_size=page_size, unread_only=unread_only)
    return Page.create([NotificationOut.model_validate(r) for r in rows], total, PageParams(page, page_size))


@router.get("/unread-count")
def unread_count(ctx: RequestContext = Depends(require_company("notifications:read")), db: Session = Depends(get_db)):
    return {"count": _service(ctx, db).unread_count()}


@router.post("/read")
def mark_read(payload: NotificationReadRequest, ctx: RequestContext = Depends(require_company("notifications:read")), db: Session = Depends(get_db)):
    return {"updated": _service(ctx, db).mark_read(payload.ids)}


@router.get("/preferences", response_model=list[NotificationPreferenceOut])
def get_preferences(ctx: RequestContext = Depends(require_company("notifications:read")), db: Session = Depends(get_db)):
    return _service(ctx, db).preferences()


@router.put("/preferences", response_model=NotificationPreferenceOut)
def upsert_preference(payload: NotificationPreferenceIn, ctx: RequestContext = Depends(require_company("notifications:read")), db: Session = Depends(get_db)):
    return _service(ctx, db).upsert_preference(payload.event_type, payload.channel, payload.enabled)
