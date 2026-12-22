from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.core.database import get_db, set_tenant_context
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.logging import request_id_ctx
from app.core.security import TokenError, decode_access_token
from app.models.tenancy import Company, User
from app.repositories.tenancy import CompanyRepository, MembershipRepository, UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise UnauthorizedError(str(exc)) from exc
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject") from exc
    user = UserRepository(db).get(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is inactive or does not exist")
    if int(payload.get("ver", 0)) != user.token_version:
        raise UnauthorizedError("Session has been revoked, please sign in again")
    request.state.token_payload = payload
    return user


def client_meta(request: Request) -> tuple[str, str | None, str | None]:
    forwarded = request.headers.get("x-forwarded-for")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else None)
    return request_id_ctx.get(), ip, request.headers.get("user-agent")


def get_context(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    x_company_id: uuid.UUID | None = Header(default=None, alias="X-Company-Id"),
) -> RequestContext:
    memberships = MembershipRepository(db).for_user(user.id)
    active = [m for m in memberships if m.status == "active"]
    membership = None
    if x_company_id is not None:
        membership = next((m for m in active if m.company_id == x_company_id), None)
    if membership is None:
        # Fall back to the token's company claim, then the first active membership.
        payload = getattr(request.state, "token_payload", {}) or {}
        try:
            token_company = uuid.UUID(payload["cid"]) if payload.get("cid") else None
        except (KeyError, ValueError, TypeError):
            token_company = None
        if token_company:
            membership = next((m for m in active if m.company_id == token_company), None)
        if membership is None and active:
            membership = active[0]

    company: Company | None = membership.company if membership else None
    if user.is_superadmin and x_company_id is not None and (membership is None or membership.company_id != x_company_id):
        company = CompanyRepository(db).get(x_company_id)
        if company is None:
            raise ForbiddenError("Company not found")
        membership = None
        set_tenant_context(db, company.id)
    elif company is not None:
        set_tenant_context(db, company.id)

    roles: tuple[str, ...] = ()
    permissions: set[str] = set()
    if membership is not None:
        roles = tuple(sorted({role.code for role in membership.roles}))
        for role in membership.roles:
            permissions.update(p.code for p in role.permissions)

    request_id, ip, user_agent = client_meta(request)
    return RequestContext(
        user=user,
        company=company,
        membership=membership,
        roles=roles,
        permissions=frozenset(permissions),
        is_superadmin=user.is_superadmin,
        request_id=request_id,
        ip_address=ip,
        user_agent=user_agent,
    )


def require_permissions(*codes: str) -> Callable:
    def dependency(ctx: RequestContext = Depends(get_context)) -> RequestContext:
        ctx.require(*codes)
        return ctx

    return dependency


def require_company(*codes: str) -> Callable:
    def dependency(ctx: RequestContext = Depends(require_permissions(*codes))) -> RequestContext:
        ctx.require_company()
        return ctx

    return dependency


def require_superadmin() -> Callable:
    def dependency(ctx: RequestContext = Depends(get_context)) -> RequestContext:
        if not ctx.is_superadmin:
            raise ForbiddenError("Platform administrator access required")
        return ctx

    return dependency


def get_optional_context(db: Session = Depends(get_db)) -> RequestContext | None:
    """Placeholder for public endpoints that may personalize when authenticated."""
    return None
