from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.chat.application.dto.message_response_dto import MessagePageResponseDto
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.domain.exceptions.chat_exceptions import ConversationNotFoundException
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository


class ListMessagesQuery(Query[MessagePageResponseDto]):
    def __init__(
        self, user_id: str, conversation_id: str, cursor: str | None = None, limit: int = 30
    ) -> None:
        self.user_id = user_id
        self.conversation_id = conversation_id
        self.cursor = cursor
        self.limit = limit


@query_handler(ListMessagesQuery)
class ListMessagesHandler(IQueryHandler[ListMessagesQuery, MessagePageResponseDto]):
    def __init__(
        self,
        conversation_repository: IConversationRepository,
        message_repository: IMessageRepository,
        attachment_url_resolver: MessageAttachmentUrlResolver,
    ) -> None:
        self._conversations = conversation_repository
        self._messages = message_repository
        self._urls = attachment_url_resolver

    async def execute(self, query: ListMessagesQuery) -> MessagePageResponseDto:
        conversation = await self._conversations.find_by_id(query.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(query.conversation_id)
        conversation.ensure_member(query.user_id)

        page = await self._messages.find_page(query.conversation_id, query.cursor, query.limit)
        return MessagePageResponseDto(
            items=await self._urls.resolve_many(MessageResponseMapper.to_dto_list(page.items)),
            next_cursor=page.next_cursor,
        )
