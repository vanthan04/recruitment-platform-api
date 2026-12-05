from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.chat.domain.entities.message_attachment import MessageAttachment
from app.modules.chat.domain.exceptions.chat_exceptions import (
    CannotEditDeletedMessageException,
    MessageAlreadyDeletedException,
    MessageContentEmptyException,
    NotMessageSenderException,
    OnlyTextMessagesEditableException,
    SystemMessageNotDeletableException,
)
from app.modules.chat.domain.value_objects.message_type import MessageType

DELETED_MESSAGE_PLACEHOLDER = "Tin nhắn này đã bị xoá"


@dataclass(kw_only=True)
class Message(BaseEntity):
    """Message aggregate root."""

    conversation_id: str
    sender_id: str
    content: str
    client_message_id: str
    message_type: MessageType = MessageType.TEXT
    deleted_at: datetime | None = None
    attachments: list[MessageAttachment] = field(default_factory=list)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def display_content(self) -> str:
        """Content as it should be shown to clients — masked once deleted."""
        return DELETED_MESSAGE_PLACEHOLDER if self.is_deleted else self.content

    def ensure_sender(self, user_id: str) -> None:
        if self.sender_id != user_id:
            raise NotMessageSenderException()

    def edit(self, new_content: str) -> None:
        if self.is_deleted:
            raise CannotEditDeletedMessageException()
        if self.message_type != MessageType.TEXT:
            raise OnlyTextMessagesEditableException()
        trimmed = new_content.strip()
        if not trimmed:
            raise MessageContentEmptyException()
        self.content = trimmed

    def soft_delete(self) -> None:
        if self.is_deleted:
            raise MessageAlreadyDeletedException()
        # A system line is the record of what happened to the application —
        # the user it is attributed to didn't write it and mustn't erase it.
        if self.message_type == MessageType.SYSTEM:
            raise SystemMessageNotDeletableException()
        self.deleted_at = utcnow()
