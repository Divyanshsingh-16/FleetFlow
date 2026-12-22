from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class UuidMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


class CompanyScopedMixin:
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class ArchivedMixin:
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None


class TenantIndexMixin:
    """Helper for declaring composite tenant indexes in subclasses."""


def tenant_index(table: str, *columns: str) -> Index:
    return Index(f"ix_{table}_company_{'_'.join(columns)}", "company_id", *columns)


class IdTimestampMixin(UuidMixin, TimestampMixin):
    pass


__all__ = [
    "Base",
    "TimestampMixin",
    "UuidMixin",
    "CompanyScopedMixin",
    "ArchivedMixin",
    "IdTimestampMixin",
    "tenant_index",
    "String",
]
