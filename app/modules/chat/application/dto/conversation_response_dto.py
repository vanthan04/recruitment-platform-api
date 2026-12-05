from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.chat.domain.value_objects.conversation_status import ConversationStatus


class ConversationParticipantDto(ResponseModel):
    id: str
    full_name: str
    avatar_url: str | None
    role: str


class ConversationResponseDto(ResponseModel):
    id: str
    status: ConversationStatus
    job_id: str
    job_title: str
    application_id: str
    application_status: str
    is_read_only: bool
    """True once the application ended (REJECTED/WITHDRAWN): readable, no new or edited messages."""
    candidate_id: str
    recruiter_id: str
    other_participant: ConversationParticipantDto
    last_message: MessageResponseDto | None
    unread_count: int
    other_last_read_at: datetime | None
    """When the other participant last read this conversation — null if never."""
    last_message_at: datetime | None
    created_at: datetime


class UnreadMessageCountDto(ResponseModel):
    count: int
