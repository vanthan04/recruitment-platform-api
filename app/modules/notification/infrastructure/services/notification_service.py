from __future__ import annotations

from app.common.cqrs.bus import CommandBus
from app.modules.notification.application.commands.create_notification_command import (
    CreateNotificationCommand,
)
from app.modules.notification.domain.ports.notification_service_port import (
    INotificationService,
    NotifyInput,
)


class NotificationService(INotificationService):
    def __init__(self, command_bus: CommandBus) -> None:
        self._commands = command_bus

    async def notify(self, input: NotifyInput) -> None:
        await self._commands.execute(
            CreateNotificationCommand(
                input.user_id, input.type, input.title, input.message, input.metadata
            )
        )
