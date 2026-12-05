from __future__ import annotations

import logging

from app.common.events.event_bus import EventBus
from app.modules.chat.application.ports.chat_notification_port import (
    ChatNotificationMetadata,
    IChatNotificationPort,
)
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_sent_event import (
    MESSAGE_SENT_EVENT,
    MessageSentEvent,
)
from app.modules.chat.infrastructure.services.chat_presence_service import ChatPresenceService

logger = logging.getLogger("ChatEventsListener")


class ChatEventsListener:
    """Notifies the recipient of a new message — only when they have no live
    socket ("online -> realtime only, offline -> notification")."""

    def __init__(
        self, presence_service: ChatPresenceService, notification_port: IChatNotificationPort
    ) -> None:
        self._presence = presence_service
        self._notifications = notification_port

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(MESSAGE_SENT_EVENT, self.handle_message_sent)

    async def handle_message_sent(self, event: MessageSentEvent) -> None:
        # A system line already has its own notification from the application
        # module — a "new message" one for the same thing would be a duplicate.
        if event.message.message_type == MessageType.SYSTEM:
            return
        if self._presence.is_online(event.recipient_id):
            return

        # Best-effort: the message is already persisted and broadcast.
        try:
            await self._notifications.notify_new_message(
                event.recipient_id,
                "Tin nhắn mới",
                f'Tin nhắn mới về "{event.job_title}": {event.preview}',
                ChatNotificationMetadata(
                    conversation_id=event.conversation_id, message_id=event.message_id
                ),
            )
        except Exception:
            logger.exception(
                "Failed to notify %s of new message %s", event.recipient_id, event.message_id
            )
