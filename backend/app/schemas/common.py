from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str


class IdResponse(BaseModel):
    id: UUID


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: object | None = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class PageQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class SortQuery(BaseModel):
    sort: str | None = None
    order: str = Field("desc", pattern="^(asc|desc)$")


class TimestampedOut(ORMModel):
    id: UUID
    created_at: datetime
    updated_at: datetime
