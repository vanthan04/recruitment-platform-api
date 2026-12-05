from __future__ import annotations

import asyncio
from dataclasses import dataclass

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
from app.modules.chat.domain.repositories.conversation_repository import (
    ConversationListRow,
    IConversationRepository,
)
from app.modules.chat.domain.repositories.message_repository import IMessageRepository, UnreadSince


@dataclass
class ListMyConversationsResult:
    conversations: list[ConversationResponseDto]
    total: int
    page: int
    limit: int


class ListMyConversationsQuery(Query[ListMyConversationsResult]):
    def __init__(self, user_id: str, page: int = 1, limit: int = 10) -> None:
        self.user_id = user_id
        self.page = page
        self.limit = limit


@query_handler(ListMyConversationsQuery)
class ListMyConversationsHandler(
    IQueryHandler[ListMyConversationsQuery, ListMyConversationsResult]
):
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

    async def execute(self, query: ListMyConversationsQuery) -> ListMyConversationsResult:
        user_id = query.user_id
        result = await self._conversations.find_many_for_user(user_id, query.page, query.limit)
        items = result.items

        jobs, applications, others, last_messages, unread_counts = await asyncio.gather(
            self._jobs.find_many_by_ids([r.conversation.job_id for r in items]),
            self._applications.find_many_by_ids([r.conversation.application_id for r in items]),
            self._users.find_many_by_ids(
                [r.conversation.other_participant_id(user_id) for r in items]
            ),
            self._messages.find_last_messages([r.conversation.id for r in items]),
            self._messages.count_unread_for_conversations(
                [UnreadSince(r.conversation.id, r.membership.last_read_at) for r in items],
                user_id,
            ),
        )

        async def to_dto(row: ConversationListRow) -> ConversationResponseDto:
            conversation = row.conversation
            job = jobs.get(conversation.job_id)
            application = applications.get(conversation.application_id)
            dto = ConversationResponseMapper.to_dto(
                conversation,
                ConversationDtoContext(
                    job_title=job.title if job else "",
                    application_status=application.status if application else "",
                    other_participant=others.get(conversation.other_participant_id(user_id)),  # type: ignore[arg-type]
                    last_message=last_messages.get(conversation.id),
                    unread_count=unread_counts.get(conversation.id, 0),
                    other_last_read_at=row.other_membership.last_read_at
                    if row.other_membership
                    else None,
                ),
            )
            dto.last_message = await self._urls.resolve_nullable(dto.last_message)
            return dto

        conversations = list(await asyncio.gather(*(to_dto(row) for row in items)))
        return ListMyConversationsResult(
            conversations=conversations, total=result.total, page=query.page, limit=query.limit
        )
