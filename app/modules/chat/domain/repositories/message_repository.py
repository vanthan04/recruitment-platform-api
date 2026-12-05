from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.modules.chat.domain.entities.message import Message


@dataclass(frozen=True)
class MessagePage:
    items: list[Message]
    next_cursor: str | None


@dataclass(frozen=True)
class UnreadSince:
    conversation_id: str
    since: datetime | None


class IMessageRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> Message | None: ...

    @abstractmethod
    async def find_by_client_message_id(
        self, conversation_id: str, client_message_id: str
    ) -> Message | None: ...

    @abstractmethod
    async def create_and_touch_conversation(self, message: Message) -> Message:
        """Persists the message and bumps the conversation's lastMessageAt in one
        transaction, so the conversation list's sort order can't go stale."""

    @abstractmethod
    async def update(self, message: Message) -> Message: ...

    @abstractmethod
    async def find_page(
        self, conversation_id: str, cursor: str | None, limit: int
    ) -> MessagePage: ...

    @abstractmethod
    async def find_last_message(self, conversation_id: str) -> Message | None: ...

    @abstractmethod
    async def count_unread(
        self, conversation_id: str, user_id: str, since: datetime | None
    ) -> int: ...

    @abstractmethod
    async def count_unread_for_user(self, user_id: str) -> int:
        """Unread messages (from others, not deleted) across all the user's conversations."""

    @abstractmethod
    async def find_last_messages(self, conversation_ids: list[str]) -> dict[str, Message]:
        """Batch form of find_last_message — one query for all conversation ids."""

    @abstractmethod
    async def count_unread_for_conversations(
        self, items: list[UnreadSince], user_id: str
    ) -> dict[str, int]:
        """Batch form of count_unread, each conversation with its own ``since``."""
