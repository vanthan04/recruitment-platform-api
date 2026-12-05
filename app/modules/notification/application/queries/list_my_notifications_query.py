from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.notification.application.dto.notification_response_dto import (
    NotificationResponseDto,
)
from app.modules.notification.application.mappers.notification_response_mapper import (
    NotificationResponseMapper,
)
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
)


@dataclass
class ListMyNotificationsResult:
    notifications: list[NotificationResponseDto]
    total: int
    page: int
    limit: int


class ListMyNotificationsQuery(Query[ListMyNotificationsResult]):
    def __init__(self, user_id: str, page: int, limit: int) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit


@query_handler(ListMyNotificationsQuery)
class ListMyNotificationsHandler(
    IQueryHandler[ListMyNotificationsQuery, ListMyNotificationsResult]
):
    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._notifications = notification_repository

    async def execute(self, query: ListMyNotificationsQuery) -> ListMyNotificationsResult:
        # The repository normalizes page/limit; the result echoes them as given (as in Nest).
        result = await self._notifications.find_all_by_user_paginated(
            query.user_id, query.page, query.limit
        )
        return ListMyNotificationsResult(
            notifications=NotificationResponseMapper.to_dto_list(result.notifications),
            total=result.total,
            page=query.page,
            limit=query.limit,
        )
