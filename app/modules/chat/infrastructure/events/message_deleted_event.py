from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto

MESSAGE_DELETED_EVENT = "message.deleted"


@dataclass(frozen=True, kw_only=True)
class MessageDeletedEvent:
    """Emitted after a soft delete. ``message`` is the already-masked DTO
    (placeholder content, no attachments), safe to broadcast as is."""

    message: MessageResponseDto
    conversation_id: str
    sender_id: str
    recipient_id: str
    event_type: str = MESSAGE_DELETED_EVENT
    occurred_at: datetime = field(default_factory=utcnow)
