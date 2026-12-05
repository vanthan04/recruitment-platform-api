from __future__ import annotations

from typing import Any

from app.common.database.models import ConversationMemberModel, ConversationModel
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.conversation_member import ConversationMember
from app.modules.chat.domain.value_objects.chat_participant_role import ChatParticipantRole
from app.modules.chat.domain.value_objects.conversation_status import ConversationStatus


class ConversationMapper:
    @staticmethod
    def to_domain(raw: ConversationModel) -> Conversation:
        return Conversation(
            id=raw.id,
            job_id=raw.job_id,
            application_id=raw.application_id,
            candidate_id=raw.candidate_id,
            recruiter_id=raw.recruiter_id,
            status=ConversationStatus(raw.status),
            last_message_at=raw.last_message_at,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
        )

    @staticmethod
    def to_persistence(conversation: Conversation) -> dict[str, Any]:
        return {
            "id": conversation.id,
            "job_id": conversation.job_id,
            "application_id": conversation.application_id,
            "candidate_id": conversation.candidate_id,
            "recruiter_id": conversation.recruiter_id,
            "status": conversation.status.value,
            "last_message_at": conversation.last_message_at,
        }


class ConversationMemberMapper:
    @staticmethod
    def to_domain(raw: ConversationMemberModel) -> ConversationMember:
        return ConversationMember(
            id=raw.id,
            conversation_id=raw.conversation_id,
            user_id=raw.user_id,
            role=ChatParticipantRole(raw.role),
            joined_at=raw.joined_at,
            last_read_at=raw.last_read_at,
        )

    @staticmethod
    def to_persistence(member: ConversationMember) -> dict[str, Any]:
        return {
            "id": member.id,
            "conversation_id": member.conversation_id,
            "user_id": member.user_id,
            "role": member.role.value,
            "joined_at": member.joined_at,
            "last_read_at": member.last_read_at,
        }
