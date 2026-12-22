from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.schemas.company import InviteResult, MembershipOut, UserInvite, UserUpdate
from app.services.company import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[MembershipOut])
def list_users(ctx: RequestContext = Depends(require_company("users:read")), db: Session = Depends(get_db)):
    return UserService(db).list(ctx)


@router.post("/invite", response_model=InviteResult, status_code=201)
def invite_user(payload: UserInvite, ctx: RequestContext = Depends(require_company("users:manage")), db: Session = Depends(get_db)):
    return UserService(db).invite(ctx, payload)


@router.patch("/{user_id}", response_model=MembershipOut)
def update_user(user_id: uuid.UUID, payload: UserUpdate, ctx: RequestContext = Depends(require_company("users:manage")), db: Session = Depends(get_db)):
    return UserService(db).update(ctx, user_id, payload)


@router.delete("/{user_id}", status_code=204)
def remove_user(user_id: uuid.UUID, ctx: RequestContext = Depends(require_company("users:manage")), db: Session = Depends(get_db)):
    UserService(db).deactivate(ctx, user_id)
    return Response(status_code=204)
