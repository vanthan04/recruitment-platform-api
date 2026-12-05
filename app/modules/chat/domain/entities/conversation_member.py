from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow
from app.modules.chat.domain.value_objects.chat_participant_role import ChatParticipantRole


@dataclass(kw_only=True)
class ConversationMember:
    conversation_id: str
    user_id: str
    role: ChatParticipantRole
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    joined_at: datetime = field(default_factory=utcnow)
    last_read_at: datetime | None = None

    def mark_read(self, at: datetime | None = None) -> None:
        self.last_read_at = at or utcnow()
