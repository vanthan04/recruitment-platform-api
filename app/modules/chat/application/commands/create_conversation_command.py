from __future__ import annotations

import asyncio

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.ownership import ensure_owner
from app.modules.chat.application.dto.conversation_response_dto import ConversationResponseDto
from app.modules.chat.application.mappers.conversation_response_mapper import (
    ConversationDtoContext,
    ConversationResponseMapper,
)
from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.application.ports.job_lookup_port import IChatJobLookupPort
from app.modules.chat.application.ports.user_lookup_port import IChatUserLookupPort
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.conversation_member import ConversationMember
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ApplicationNotAcceptedException,
    ChatApplicationNotFoundException,
    ChatJobNotFoundException,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.domain.value_objects.chat_eligible_application_status import (
    is_chat_eligible_application_status,
)
from app.modules.chat.domain.value_objects.chat_participant_role import ChatParticipantRole


class CreateConversationCommand(Command[ConversationResponseDto]):
    def __init__(self, recruiter_id: str, application_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.application_id = application_id


@command_handler(CreateConversationCommand)
class CreateConversationHandler(
    ICommandHandler[CreateConversationCommand, ConversationResponseDto]
):
    def __init__(
        self,
        conversation_repository: IConversationRepository,
        message_repository: IMessageRepository,
        application_lookup: IChatApplicationLookupPort,
        job_lookup: IChatJobLookupPort,
        user_lookup: IChatUserLookupPort,
        attachment_url_resolver: MessageAttachmentUrlResolver,
    ) -> None:
        self._conversations = conversation_repository
        self._messages = message_repository
        self._applications = application_lookup
        self._jobs = job_lookup
        self._users = user_lookup
        self._urls = attachment_url_resolver

    async def execute(self, command: CreateConversationCommand) -> ConversationResponseDto:
        application = await self._applications.find_by_id(command.application_id)
        if application is None:
            raise ChatApplicationNotFoundException(command.application_id)

        if not is_chat_eligible_application_status(application.status):
            raise ApplicationNotAcceptedException()

        job = await self._jobs.find_by_id(application.job_id)
        if job is None:
            raise ChatJobNotFoundException(application.job_id)

        ensure_owner(
            job.posted_by_id,
            command.recruiter_id,
            "Only the job poster can start this conversation",
            "CHAT_CONVERSATION_START_ACCESS_DENIED",
        )

        conversation = Conversation(
            job_id=job.id,
            application_id=application.id,
            candidate_id=application.user_id,
            recruiter_id=command.recruiter_id,
        )
        members = [
            ConversationMember(
                conversation_id=conversation.id,
                user_id=application.user_id,
                role=ChatParticipantRole.CANDIDATE,
            ),
            ConversationMember(
                conversation_id=conversation.id,
                user_id=command.recruiter_id,
                role=ChatParticipantRole.RECRUITER,
            ),
        ]

        saved = (
            await self._conversations.find_or_create_for_application(conversation, members)
        ).conversation

        # `saved` may be one that already existed (resumed) — the candidate may
        # have read it before, so don't assume "never".
        candidate, candidate_membership = await asyncio.gather(
            self._users.find_by_id(saved.candidate_id),
            self._conversations.find_membership(saved.id, saved.candidate_id),
        )

        dto = ConversationResponseMapper.to_dto(
            saved,
            ConversationDtoContext(
                job_title=job.title,
                application_status=application.status,
                other_participant=candidate,  # type: ignore[arg-type]
                last_message=await self._messages.find_last_message(saved.id),
                unread_count=0,
                other_last_read_at=candidate_membership.last_read_at
                if candidate_membership
                else None,
            ),
        )
        dto.last_message = await self._urls.resolve_nullable(dto.last_message)
        return dto
