from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.notification.application.dto.notification_response_dto import (
    NotificationResponseDto,
)
from app.modules.notification.application.mappers.notification_response_mapper import (
    NotificationResponseMapper,
)
from app.modules.notification.domain.exceptions.notification_exceptions import (
    NotificationNotFoundException,
)
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
)


class MarkAsReadCommand(Command[NotificationResponseDto]):
    def __init__(self, user_id: str, notification_id: str) -> None:
        self.user_id = user_id
        self.notification_id = notification_id


@command_handler(MarkAsReadCommand)
class MarkAsReadHandler(ICommandHandler[MarkAsReadCommand, NotificationResponseDto]):
    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._notifications = notification_repository

    async def execute(self, command: MarkAsReadCommand) -> NotificationResponseDto:
        notification = await self._notifications.find_by_id(command.notification_id)
        # Someone else's notification is "not found", never "forbidden": no leak.
        if notification is None or notification.user_id != command.user_id:
            raise NotificationNotFoundException(command.notification_id)

        notification.mark_as_read()

        updated = await self._notifications.update(notification)
        return NotificationResponseMapper.to_dto(updated)
