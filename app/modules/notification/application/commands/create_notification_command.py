from __future__ import annotations

from typing import Any

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.notification.domain.entities.notification import Notification
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType


class CreateNotificationCommand(Command[None]):
    """Internal command — dispatched by event listeners and NotificationService,
    not exposed via the controller."""

    def __init__(
        self,
        user_id: str,
        type: NotificationType,
        title: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.user_id = user_id
        self.type = type
        self.title = title
        self.message = message
        self.metadata = metadata


@command_handler(CreateNotificationCommand)
class CreateNotificationHandler(ICommandHandler[CreateNotificationCommand, None]):
    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._notifications = notification_repository

    async def execute(self, command: CreateNotificationCommand) -> None:
        await self._notifications.save(
            Notification(
                user_id=command.user_id,
                type=command.type,
                title=command.title,
                message=command.message,
                metadata=command.metadata,
            )
        )
