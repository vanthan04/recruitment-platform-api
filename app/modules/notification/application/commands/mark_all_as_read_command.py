from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
)


class MarkAllAsReadCommand(Command[None]):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


@command_handler(MarkAllAsReadCommand)
class MarkAllAsReadHandler(ICommandHandler[MarkAllAsReadCommand, None]):
    def __init__(self, notification_repository: INotificationRepository) -> None:
        self._notifications = notification_repository

    async def execute(self, command: MarkAllAsReadCommand) -> None:
        await self._notifications.mark_all_as_read(command.user_id)
