from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ChatNotificationMetadata:
    conversation_id: str
    message_id: str

    def to_dict(self) -> dict[str, str]:
        return {"conversationId": self.conversation_id, "messageId": self.message_id}


class IChatNotificationPort(ABC):
    """Narrow port for what chat needs from the notification module — just "tell
    this user about a new message", not the whole INotificationService."""

    @abstractmethod
    async def notify_new_message(
        self, recipient_id: str, title: str, message: str, metadata: ChatNotificationMetadata
    ) -> None: ...
