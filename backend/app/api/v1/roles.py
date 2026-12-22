from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_context, require_company
from app.core.context import RequestContext
from app.core.database import get_db
from app.schemas.company import PermissionOut, RoleCreate, RoleUpdate, RoleWithPermissions
from app.services.company import RoleService

router = APIRouter(prefix="/roles", tags=["roles"])


def _role_out(role) -> RoleWithPermissions:
    return RoleWithPermissions(
        id=role.id, code=role.code, name=role.name, description=role.description,
        is_system=role.is_system, company_id=role.company_id,
        permissions=sorted(p.code for p in role.permissions),
    )


@router.get("", response_model=list[RoleWithPermissions])
def list_roles(ctx: RequestContext = Depends(require_company("roles:read")), db: Session = Depends(get_db)):
    return [_role_out(r) for r in RoleService(db).list(ctx)]


@router.get("/permissions", response_model=list[PermissionOut])
def permissions_catalog(ctx: RequestContext = Depends(get_context), db: Session = Depends(get_db)):
    return RoleService(db).permissions_catalog()


@router.post("", response_model=RoleWithPermissions, status_code=201)
def create_role(payload: RoleCreate, ctx: RequestContext = Depends(require_company("roles:manage")), db: Session = Depends(get_db)):
    return _role_out(RoleService(db).create(ctx, payload))


@router.patch("/{role_id}", response_model=RoleWithPermissions)
def update_role(role_id: uuid.UUID, payload: RoleUpdate, ctx: RequestContext = Depends(require_company("roles:manage")), db: Session = Depends(get_db)):
    return _role_out(RoleService(db).update(ctx, role_id, payload))


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: uuid.UUID, ctx: RequestContext = Depends(require_company("roles:manage")), db: Session = Depends(get_db)):
    RoleService(db).delete(ctx, role_id)
    return Response(status_code=204)
