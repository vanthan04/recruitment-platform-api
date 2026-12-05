from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto

MESSAGE_UPDATED_EVENT = "message.updated"


@dataclass(frozen=True, kw_only=True)
class MessageUpdatedEvent:
    """Emitted after a message's content is edited; ChatGateway broadcasts it."""

    message: MessageResponseDto
    conversation_id: str
    sender_id: str
    recipient_id: str
    event_type: str = MESSAGE_UPDATED_EVENT
    occurred_at: datetime = field(default_factory=utcnow)
