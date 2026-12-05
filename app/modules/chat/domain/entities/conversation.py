from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.chat.domain.exceptions.chat_exceptions import NotConversationMemberException
from app.modules.chat.domain.value_objects.conversation_status import ConversationStatus


@dataclass(kw_only=True)
class Conversation(BaseEntity):
    """Conversation aggregate root.

    Always exactly two fixed participants — the candidate and the recruiter of
    the JobApplication it originated from — denormalized onto the aggregate so
    membership checks don't need a join.
    """

    job_id: str
    application_id: str
    candidate_id: str
    recruiter_id: str
    status: ConversationStatus = ConversationStatus.ACTIVE
    last_message_at: datetime | None = None

    def is_member(self, user_id: str) -> bool:
        return user_id in (self.candidate_id, self.recruiter_id)

    def ensure_member(self, user_id: str) -> None:
        if not self.is_member(user_id):
            raise NotConversationMemberException()

    def other_participant_id(self, user_id: str) -> str:
        self.ensure_member(user_id)
        return self.recruiter_id if self.candidate_id == user_id else self.candidate_id

    def touch(self, at: datetime | None = None) -> None:
        self.last_message_at = at or utcnow()
