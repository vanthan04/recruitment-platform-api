from __future__ import annotations

from app.modules.chat.application.ports.chat_notification_port import (
    ChatNotificationMetadata,
    IChatNotificationPort,
)
from app.modules.notification.domain.ports.notification_service_port import (
    INotificationService,
    NotifyInput,
)
from app.modules.notification.domain.value_objects.notification_type import NotificationType


class ChatNotificationAdapter(IChatNotificationPort):
    def __init__(self, notification_service: INotificationService) -> None:
        self._notifications = notification_service

    async def notify_new_message(
        self, recipient_id: str, title: str, message: str, metadata: ChatNotificationMetadata
    ) -> None:
        await self._notifications.notify(
            NotifyInput(
                user_id=recipient_id,
                type=NotificationType.NEW_MESSAGE,
                title=title,
                message=message,
                metadata=metadata.to_dict(),
            )
        )
