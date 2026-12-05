from __future__ import annotations

from typing import Any

from app.common.database.models import MessageModel
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.entities.message_attachment import MessageAttachment
from app.modules.chat.domain.value_objects.message_type import MessageType


class MessageMapper:
    @staticmethod
    def to_domain(raw: MessageModel) -> Message:
        return Message(
            id=raw.id,
            conversation_id=raw.conversation_id,
            sender_id=raw.sender_id,
            content=raw.content,
            message_type=MessageType(raw.message_type),
            client_message_id=raw.client_message_id,
            deleted_at=raw.deleted_at,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
            attachments=[
                MessageAttachment(
                    id=a.id,
                    message_id=a.message_id,
                    file_name=a.file_name,
                    file_url=a.file_url,
                    mime_type=a.mime_type,
                    file_size=a.file_size,
                    created_at=a.created_at,
                )
                for a in raw.attachments
            ],
        )

    @staticmethod
    def to_persistence(message: Message) -> dict[str, Any]:
        return {
            "id": message.id,
            "conversation_id": message.conversation_id,
            "sender_id": message.sender_id,
            "content": message.content,
            "message_type": message.message_type.value,
            "client_message_id": message.client_message_id,
            "deleted_at": message.deleted_at,
        }

    @staticmethod
    def attachments_to_persistence(message: Message) -> list[dict[str, Any]]:
        return [
            {
                "id": a.id,
                "file_name": a.file_name,
                "file_url": a.file_url,
                "mime_type": a.mime_type,
                "file_size": a.file_size,
            }
            for a in message.attachments
        ]
