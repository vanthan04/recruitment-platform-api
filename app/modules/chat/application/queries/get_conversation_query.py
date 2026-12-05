from __future__ import annotations

import asyncio

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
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
from app.modules.chat.domain.exceptions.chat_exceptions import ConversationNotFoundException
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository


class GetConversationQuery(Query[ConversationResponseDto]):
    def __init__(self, user_id: str, conversation_id: str) -> None:
        self.user_id = user_id
        self.conversation_id = conversation_id


@query_handler(GetConversationQuery)
class GetConversationHandler(IQueryHandler[GetConversationQuery, ConversationResponseDto]):
    def __init__(
        self,
        conversation_repository: IConversationRepository,
        message_repository: IMessageRepository,
        job_lookup: IChatJobLookupPort,
        application_lookup: IChatApplicationLookupPort,
        user_lookup: IChatUserLookupPort,
        attachment_url_resolver: MessageAttachmentUrlResolver,
    ) -> None:
        self._conversations = conversation_repository
        self._messages = message_repository
        self._jobs = job_lookup
        self._applications = application_lookup
        self._users = user_lookup
        self._urls = attachment_url_resolver

    async def execute(self, query: GetConversationQuery) -> ConversationResponseDto:
        conversation = await self._conversations.find_by_id(query.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(query.conversation_id)
        conversation.ensure_member(query.user_id)

        other_id = conversation.other_participant_id(query.user_id)
        (
            membership,
            other_membership,
            job,
            application,
            other_participant,
            last_message,
        ) = await asyncio.gather(
            self._conversations.find_membership(query.conversation_id, query.user_id),
            self._conversations.find_membership(query.conversation_id, other_id),
            self._jobs.find_by_id(conversation.job_id),
            self._applications.find_by_id(conversation.application_id),
            self._users.find_by_id(other_id),
            self._messages.find_last_message(query.conversation_id),
        )

        unread_count = await self._messages.count_unread(
            query.conversation_id,
            query.user_id,
            membership.last_read_at if membership else None,
        )

        dto = ConversationResponseMapper.to_dto(
            conversation,
            ConversationDtoContext(
                job_title=job.title if job else "",
                application_status=application.status if application else "",
                other_participant=other_participant,  # type: ignore[arg-type]
                last_message=last_message,
                unread_count=unread_count,
                other_last_read_at=other_membership.last_read_at if other_membership else None,
            ),
        )
        dto.last_message = await self._urls.resolve_nullable(dto.last_message)
        return dto
