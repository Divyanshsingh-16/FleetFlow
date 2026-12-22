from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.tenancy import AuthToken, Company, CompanyMembership, Permission, RefreshToken, Role, User
from app.repositories.base import BaseRepository


class CompanyRepository(BaseRepository[Company]):
    model = Company
    searchable = ("name", "slug")
    sortable = ("name", "created_at", "status")

    def get_by_slug(self, slug: str) -> Company | None:
        return self.db.execute(select(Company).where(Company.slug == slug)).scalars().first()


class UserRepository(BaseRepository[User]):
    model = User
    searchable = ("email", "full_name")
    sortable = ("email", "full_name", "created_at")

    def get_by_email(self, email: str) -> User | None:
        return self.db.execute(select(User).where(User.email == email.lower())).scalars().first()


class MembershipRepository(BaseRepository[CompanyMembership]):
    model = CompanyMembership

    def for_user(self, user_id: uuid.UUID) -> list[CompanyMembership]:
        stmt = (
            select(CompanyMembership)
            .options(joinedload(CompanyMembership.company), selectinload(CompanyMembership.roles).selectinload(Role.permissions))
            .where(CompanyMembership.user_id == user_id)
            .order_by(CompanyMembership.created_at.asc())
        )
        return list(self.db.execute(stmt).unique().scalars().all())

    def for_user_and_company(self, user_id: uuid.UUID, company_id: uuid.UUID) -> CompanyMembership | None:
        stmt = (
            select(CompanyMembership)
            .options(joinedload(CompanyMembership.company), selectinload(CompanyMembership.roles).selectinload(Role.permissions))
            .where(CompanyMembership.user_id == user_id, CompanyMembership.company_id == company_id)
        )
        return self.db.execute(stmt).unique().scalars().first()

    def list_with_users(self, db: Session, company_id: uuid.UUID):
        stmt = (
            select(CompanyMembership)
            .options(joinedload(CompanyMembership.user), selectinload(CompanyMembership.roles))
            .where(CompanyMembership.company_id == company_id)
            .order_by(CompanyMembership.created_at.asc())
        )
        return list(db.execute(stmt).unique().scalars().all())


class RoleRepository(BaseRepository[Role]):
    model = Role

    def available_for_company(self, company_id: uuid.UUID) -> list[Role]:
        stmt = (
            select(Role)
            .options(selectinload(Role.permissions))
            .where((Role.company_id == company_id) | (Role.company_id.is_(None)))
            .order_by(Role.is_system.desc(), Role.name.asc())
        )
        return list(self.db.execute(stmt).unique().scalars().all())

    def by_codes(self, company_id: uuid.UUID, codes: list[str]) -> list[Role]:
        if not codes:
            return []
        stmt = (
            select(Role)
            .options(selectinload(Role.permissions))
            .where(
                Role.code.in_(codes),
                (Role.company_id == company_id) | (Role.company_id.is_(None)),
            )
        )
        return list(self.db.execute(stmt).unique().scalars().all())

    def get_by_code(self, code: str, company_id: uuid.UUID | None) -> Role | None:
        stmt = select(Role).where(Role.code == code)
        stmt = stmt.where(Role.company_id == company_id) if company_id else stmt.where(Role.company_id.is_(None))
        return self.db.execute(stmt).scalars().first()

    def by_code_any_scope(self, code: str) -> Role | None:
        return self.db.execute(select(Role).where(Role.code == code, Role.company_id.is_(None))).scalars().first()


class PermissionRepository(BaseRepository[Permission]):
    model = Permission

    def by_codes(self, codes: list[str]) -> list[Permission]:
        if not codes:
            return []
        return list(self.db.execute(select(Permission).where(Permission.code.in_(codes))).scalars().all())

    def all_codes(self) -> set[str]:
        return set(self.db.execute(select(Permission.code)).scalars().all())


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    model = RefreshToken

    def by_hash(self, token_hash: str) -> RefreshToken | None:
        return self.db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).scalars().first()

    def revoke_all_for_user(self, user_id: uuid.UUID, when) -> None:
        for token in self.db.execute(
            select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        ).scalars():
            token.revoked_at = when


class AuthTokenRepository(BaseRepository[AuthToken]):
    model = AuthToken

    def by_hash(self, token_hash: str, purpose: str) -> AuthToken | None:
        stmt = select(AuthToken).where(AuthToken.token_hash == token_hash, AuthToken.purpose == purpose)
        return self.db.execute(stmt).scalars().first()
