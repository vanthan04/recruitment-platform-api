from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.modules.chat.domain.value_objects.message_type import MessageType


class MessageAttachmentResponseDto(ResponseModel):
    id: str
    file_name: str
    file_url: str
    mime_type: str
    file_size: int


class MessageResponseDto(ResponseModel):
    id: str
    conversation_id: str
    sender_id: str
    content: str
    message_type: MessageType
    client_message_id: str
    is_deleted: bool
    attachments: list[MessageAttachmentResponseDto]
    created_at: datetime
    updated_at: datetime


class MessagePageResponseDto(ResponseModel):
    items: list[MessageResponseDto]
    next_cursor: str | None
