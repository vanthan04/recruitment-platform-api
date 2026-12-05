from __future__ import annotations

from app.modules.notification.application.dto.notification_response_dto import (
    NotificationResponseDto,
)
from app.modules.notification.domain.entities.notification import Notification


class NotificationResponseMapper:
    @staticmethod
    def to_dto(notification: Notification) -> NotificationResponseDto:
        return NotificationResponseDto(
            id=notification.id,
            type=notification.type,
            title=notification.title,
            message=notification.message,
            read_at=notification.read_at,
            metadata=notification.metadata,
            created_at=notification.created_at,
        )

    @staticmethod
    def to_dto_list(notifications: list[Notification]) -> list[NotificationResponseDto]:
        return [NotificationResponseMapper.to_dto(n) for n in notifications]
