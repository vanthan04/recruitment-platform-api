from __future__ import annotations

from app.common.utils.pagination import normalize_pagination
from app.modules.notification.domain.entities.notification import Notification
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
    PaginatedNotifications,
)
from app.modules.notification.infrastructure.persistence.mappers.notification_mapper import (
    NotificationMapper,
)
from app.modules.notification.infrastructure.persistence.sqlalchemy.notification_sqlalchemy_repository import (  # noqa: E501
    NotificationSqlAlchemyRepository,
)


class NotificationInfraRepository(INotificationRepository):
    def __init__(self, notification_sqlalchemy: NotificationSqlAlchemyRepository) -> None:
        self._notifications = notification_sqlalchemy

    async def find_by_id(self, id: str) -> Notification | None:
        raw = await self._notifications.find_by_id(id)
        return NotificationMapper.to_domain(raw) if raw else None

    async def find_all_by_user_paginated(
        self, user_id: str, page: int, limit: int
    ) -> PaginatedNotifications:
        p = normalize_pagination(page, limit)
        rows, total = await self._notifications.find_all_by_user_paginated(user_id, p.skip, p.limit)
        return PaginatedNotifications(
            notifications=[NotificationMapper.to_domain(r) for r in rows], total=total
        )

    async def save(self, notification: Notification) -> Notification:
        raw = await self._notifications.create(NotificationMapper.to_persistence(notification))
        return NotificationMapper.to_domain(raw)

    async def update(self, notification: Notification) -> Notification:
        raw = await self._notifications.update(
            notification.id, NotificationMapper.to_persistence(notification)
        )
        return NotificationMapper.to_domain(raw)

    async def mark_all_as_read(self, user_id: str) -> None:
        await self._notifications.mark_all_as_read(user_id)
