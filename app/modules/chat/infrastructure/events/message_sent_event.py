from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto

MESSAGE_SENT_EVENT = "message.sent"


@dataclass(frozen=True, kw_only=True)
class MessageSentEvent:
    """Emitted after a message is persisted, whichever transport (REST or WS)
    created it: the single place the realtime broadcast (ChatGateway) and the
    offline notification (ChatEventsListener) hang off."""

    message: MessageResponseDto
    conversation_id: str
    sender_id: str
    recipient_id: str
    job_title: str
    preview: str
    event_type: str = MESSAGE_SENT_EVENT
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def message_id(self) -> str:
        return self.message.id
