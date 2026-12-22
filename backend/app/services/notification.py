from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.realtime import tracking_hub
from app.models.notifications import Notification, NotificationPreference
from app.models.tenancy import CompanyMembership, Permission, Role, membership_roles, role_permissions

logger = logging.getLogger(__name__)


def users_with_permission(db: Session, company_id: uuid.UUID, permission_code: str) -> list[uuid.UUID]:
    stmt = (
        select(CompanyMembership.user_id)
        .join(membership_roles, membership_roles.c.membership_id == CompanyMembership.id)
        .join(Role, Role.id == membership_roles.c.role_id)
        .join(role_permissions, role_permissions.c.role_id == Role.id)
        .join(Permission, Permission.id == role_permissions.c.permission_id)
        .where(
            CompanyMembership.company_id == company_id,
            CompanyMembership.status == "active",
            Permission.code == permission_code,
        )
        .distinct()
    )
    return [row for row in db.execute(stmt).scalars().all()]


def create_notifications(
    db: Session,
    *,
    company_id: uuid.UUID,
    user_ids: list[uuid.UUID],
    type: str,
    title: str,
    body: str | None = None,
    data: dict | None = None,
) -> list[Notification]:
    created: list[Notification] = []
    for user_id in dict.fromkeys(user_ids):
        pref = db.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.company_id == company_id,
                NotificationPreference.event_type == type,
                NotificationPreference.channel == "in_app",
            )
        ).scalars().first()
        if pref is not None and not pref.enabled:
            continue
        notification = Notification(
            company_id=company_id,
            user_id=user_id,
            type=type,
            title=title,
            body=body,
            data=data or {},
        )
        db.add(notification)
        created.append(notification)
    if created:
        _push_realtime(company_id, created)
    return created


def notify_permission(
    db: Session,
    *,
    company_id: uuid.UUID,
    permission: str,
    type: str,
    title: str,
    body: str | None = None,
    data: dict | None = None,
) -> list[Notification]:
    return create_notifications(
        db,
        company_id=company_id,
        user_ids=users_with_permission(db, company_id, permission),
        type=type,
        title=title,
        body=body,
        data=data,
    )


def _push_realtime(company_id: uuid.UUID, notifications: list[Notification]) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    for notification in notifications:
        loop.create_task(
            tracking_hub.publish(
                str(company_id),
                {
                    "event": "notification",
                    "notification": {
                        "id": str(notification.id),
                        "type": notification.type,
                        "title": notification.title,
                        "body": notification.body,
                        "created_at": datetime.now(UTC).isoformat(),
                    },
                },
            )
        )


class NotificationService:
    def __init__(self, db: Session, company_id: uuid.UUID, user_id: uuid.UUID):
        self.db = db
        self.company_id = company_id
        self.user_id = user_id

    def _base(self):
        return select(Notification).where(
            Notification.company_id == self.company_id, Notification.user_id == self.user_id
        )

    def list(self, *, page: int, page_size: int, unread_only: bool = False) -> tuple[list[Notification], int]:
        from sqlalchemy import func

        stmt = self._base()
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        total = self.db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = list(
            self.db.execute(
                stmt.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
            ).scalars()
        )
        return rows, int(total)

    def unread_count(self) -> int:
        from sqlalchemy import func

        return int(
            self.db.execute(
                select(func.count()).select_from(self._base().where(Notification.read_at.is_(None)).subquery())
            ).scalar_one()
        )

    def mark_read(self, ids: list[uuid.UUID] | None = None) -> int:
        stmt = self._base().where(Notification.read_at.is_(None))
        if ids:
            stmt = stmt.where(Notification.id.in_(ids))
        rows = list(self.db.execute(stmt).scalars())
        now = datetime.now(UTC)
        for row in rows:
            row.read_at = now
        self.db.commit()
        return len(rows)

    def preferences(self) -> list[NotificationPreference]:
        return list(
            self.db.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == self.user_id,
                    NotificationPreference.company_id == self.company_id,
                )
            ).scalars()
        )

    def upsert_preference(self, event_type: str, channel: str, enabled: bool) -> NotificationPreference:
        pref = self.db.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == self.user_id,
                NotificationPreference.company_id == self.company_id,
                NotificationPreference.event_type == event_type,
                NotificationPreference.channel == channel,
            )
        ).scalars().first()
        if pref is None:
            pref = NotificationPreference(
                user_id=self.user_id, company_id=self.company_id,
                event_type=event_type, channel=channel, enabled=enabled,
            )
            self.db.add(pref)
        else:
            pref.enabled = enabled
        self.db.commit()
        self.db.refresh(pref)
        return pref
