from __future__ import annotations

from app.modules.chat.application.dto.message_response_dto import (
    MessageAttachmentResponseDto,
    MessageResponseDto,
)
from app.modules.chat.domain.entities.message import Message


class MessageResponseMapper:
    @staticmethod
    def to_dto(message: Message) -> MessageResponseDto:
        return MessageResponseDto(
            id=message.id,
            conversation_id=message.conversation_id,
            sender_id=message.sender_id,
            content=message.display_content(),
            message_type=message.message_type,
            client_message_id=message.client_message_id,
            is_deleted=message.is_deleted,
            # A deleted message never exposes its attachments.
            attachments=[]
            if message.is_deleted
            else [
                MessageAttachmentResponseDto(
                    id=a.id,
                    file_name=a.file_name,
                    file_url=a.file_url,
                    mime_type=a.mime_type,
                    file_size=a.file_size,
                )
                for a in message.attachments
            ],
            created_at=message.created_at,
            updated_at=message.updated_at,
        )

    @staticmethod
    def to_dto_list(messages: list[Message]) -> list[MessageResponseDto]:
        return [MessageResponseMapper.to_dto(m) for m in messages]
