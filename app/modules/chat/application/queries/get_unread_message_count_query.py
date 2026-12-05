from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.chat.application.dto.conversation_response_dto import UnreadMessageCountDto
from app.modules.chat.domain.repositories.message_repository import IMessageRepository


class GetUnreadMessageCountQuery(Query[UnreadMessageCountDto]):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


@query_handler(GetUnreadMessageCountQuery)
class GetUnreadMessageCountHandler(
    IQueryHandler[GetUnreadMessageCountQuery, UnreadMessageCountDto]
):
    """Backs the unread badge on the "Tin nhắn" nav item."""

    def __init__(self, message_repository: IMessageRepository) -> None:
        self._messages = message_repository

    async def execute(self, query: GetUnreadMessageCountQuery) -> UnreadMessageCountDto:
        return UnreadMessageCountDto(
            count=await self._messages.count_unread_for_user(query.user_id)
        )
