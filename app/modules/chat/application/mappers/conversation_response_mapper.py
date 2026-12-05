from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.modules.chat.application.dto.conversation_response_dto import (
    ConversationParticipantDto,
    ConversationResponseDto,
)
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.ports.user_lookup_port import ChatUserLookupResult
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.value_objects.chat_eligible_application_status import (
    is_chat_closed_application_status,
)


@dataclass(frozen=True, kw_only=True)
class ConversationDtoContext:
    job_title: str
    application_status: str
    other_participant: ChatUserLookupResult
    last_message: Message | None
    unread_count: int
    other_last_read_at: datetime | None


class ConversationResponseMapper:
    @staticmethod
    def to_dto(conversation: Conversation, ctx: ConversationDtoContext) -> ConversationResponseDto:
        participant = ctx.other_participant
        return ConversationResponseDto(
            id=conversation.id,
            status=conversation.status,
            job_id=conversation.job_id,
            job_title=ctx.job_title,
            application_id=conversation.application_id,
            application_status=ctx.application_status,
            is_read_only=is_chat_closed_application_status(ctx.application_status),
            candidate_id=conversation.candidate_id,
            recruiter_id=conversation.recruiter_id,
            other_participant=ConversationParticipantDto(
                id=participant.id,
                full_name=participant.full_name,
                avatar_url=participant.avatar_url,
                role=participant.role,
            ),
            last_message=MessageResponseMapper.to_dto(ctx.last_message)
            if ctx.last_message
            else None,
            unread_count=ctx.unread_count,
            other_last_read_at=ctx.other_last_read_at,
            last_message_at=conversation.last_message_at,
            created_at=conversation.created_at,
        )
