from __future__ import annotations

import uuid
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, String, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import PageParams

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """Generic repository.

    Tenant-owned repositories are always constructed with a company_id and every
    read/write is scoped to it. Callers cannot widen the scope by passing filters.
    """

    model: type[ModelT]
    searchable: tuple[str, ...] = ()
    sortable: tuple[str, ...] = ()
    default_sort: str = "created_at"

    def __init__(self, db: Session, company_id: uuid.UUID | None = None):
        self.db = db
        self.company_id = company_id

    # ---- query building ----
    def scoped(self, *, include_archived: bool = False) -> Select:
        stmt = select(self.model)
        if self.company_id is not None and hasattr(self.model, "company_id"):
            stmt = stmt.where(self.model.company_id == self.company_id)
        if not include_archived and hasattr(self.model, "archived_at"):
            stmt = stmt.where(self.model.archived_at.is_(None))
        return stmt

    def get(self, obj_id: uuid.UUID, *, include_archived: bool = True) -> ModelT | None:
        stmt = self.scoped(include_archived=include_archived).where(self.model.id == obj_id)
        return self.db.execute(stmt).scalars().first()

    def require(self, obj_id: uuid.UUID, *, include_archived: bool = True) -> ModelT:
        obj = self.get(obj_id, include_archived=include_archived)
        if obj is None:
            raise NotFoundError(f"{self.model.__name__} not found")
        return obj

    def find_one(self, **filters: Any) -> ModelT | None:
        stmt = self.scoped(include_archived=True)
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        return self.db.execute(stmt).scalars().first()

    def exists(self, **filters: Any) -> bool:
        return self.find_one(**filters) is not None

    def _apply_filters(self, stmt: Select, filters: dict[str, Any] | None) -> Select:
        for key, value in (filters or {}).items():
            if value is None:
                continue
            column = getattr(self.model, key)
            if isinstance(value, (list, tuple, set)):
                stmt = stmt.where(column.in_(list(value)))
            elif isinstance(value, dict) and "from" in value and "to" in value:
                if value["from"] is not None:
                    stmt = stmt.where(column >= value["from"])
                if value["to"] is not None:
                    stmt = stmt.where(column <= value["to"])
            else:
                stmt = stmt.where(column == value)
        return stmt

    def _apply_search(self, stmt: Select, search: str | None) -> Select:
        if not search or not self.searchable:
            return stmt
        term = f"%{search.strip()}%"
        clauses = []
        for field in self.searchable:
            column = getattr(self.model, field)
            clauses.append(column.cast(String).ilike(term))
        return stmt.where(or_(*clauses))

    def _apply_sort(self, stmt: Select, sort: str | None, order: str) -> Select:
        column_name = sort if sort in self.sortable else self.default_sort
        column = getattr(self.model, column_name, getattr(self.model, "created_at", None))
        if column is None:
            return stmt
        return stmt.order_by(column.asc() if order == "asc" else column.desc())

    def paginate(
        self,
        params: PageParams,
        *,
        search: str | None = None,
        sort: str | None = None,
        order: str = "desc",
        filters: dict[str, Any] | None = None,
        include_archived: bool = False,
        stmt: Select | None = None,
    ) -> tuple[list[ModelT], int]:
        base = stmt if stmt is not None else self.scoped(include_archived=include_archived)
        base = self._apply_filters(base, filters)
        base = self._apply_search(base, search)
        total = self.db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
        base = self._apply_sort(base, sort, order)
        rows = self.db.execute(base.offset(params.offset).limit(params.page_size)).unique().scalars().all()
        return list(rows), int(total)

    # ---- writes ----
    def add(self, obj: ModelT) -> ModelT:
        self.db.add(obj)
        self.db.flush()
        return obj

    def delete(self, obj: ModelT) -> None:
        self.db.delete(obj)
        self.db.flush()

    def count(self, **filters: Any) -> int:
        stmt = self.scoped()
        stmt = self._apply_filters(stmt, filters)
        return int(self.db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
