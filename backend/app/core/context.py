from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.core.exceptions import ForbiddenError
from app.models.tenancy import Company, CompanyMembership, User


@dataclass(frozen=True)
class RequestContext:
    user: User
    company: Company | None
    membership: CompanyMembership | None
    roles: tuple[str, ...] = ()
    permissions: frozenset[str] = field(default_factory=frozenset)
    is_superadmin: bool = False
    request_id: str = "-"
    ip_address: str | None = None
    user_agent: str | None = None

    @property
    def company_id(self) -> UUID | None:
        return self.company.id if self.company else None

    def has_role(self, *codes: str) -> bool:
        return self.is_superadmin or any(code in self.roles for code in codes)

    def can(self, code: str) -> bool:
        return self.is_superadmin or code in self.permissions

    def require(self, *codes: str) -> None:
        if not all(self.can(code) for code in codes):
            raise ForbiddenError("You do not have permission to perform this action")

    def require_company(self) -> Company:
        if self.company is None:
            raise ForbiddenError("No active company context for this account")
        return self.company
