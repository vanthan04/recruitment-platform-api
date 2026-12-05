from __future__ import annotations

from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.common.database.errors import is_unique_violation
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.repositories.message_repository import (
    IMessageRepository,
    MessagePage,
    UnreadSince,
)
from app.modules.chat.infrastructure.persistence.mappers.message_mapper import MessageMapper
from app.modules.chat.infrastructure.persistence.sqlalchemy.message_sqlalchemy_repository import (
    MessageSqlAlchemyRepository,
)


class MessageInfraRepository(IMessageRepository):
    def __init__(self, message_sqlalchemy: MessageSqlAlchemyRepository) -> None:
        self._messages = message_sqlalchemy

    async def find_by_id(self, id: str) -> Message | None:
        raw = await self._messages.find_by_id(id)
        return MessageMapper.to_domain(raw) if raw else None

    async def find_by_client_message_id(
        self, conversation_id: str, client_message_id: str
    ) -> Message | None:
        raw = await self._messages.find_by_conversation_id_and_client_message_id(
            conversation_id, client_message_id
        )
        return MessageMapper.to_domain(raw) if raw else None

    async def create_and_touch_conversation(self, message: Message) -> Message:
        try:
            raw = await self._messages.create_and_touch_conversation(
                MessageMapper.to_persistence(message),
                MessageMapper.attachments_to_persistence(message),
            )
        except IntegrityError as error:
            # Two concurrent sends (a WS reconnect racing a REST retry) both
            # passed the handler's lookup; the unique (conversationId,
            # clientMessageId) index is the real guard.
            if is_unique_violation(error):
                existing = await self._messages.find_by_conversation_id_and_client_message_id(
                    message.conversation_id, message.client_message_id
                )
                if existing is not None:
                    return MessageMapper.to_domain(existing)
            raise
        return MessageMapper.to_domain(raw)

    async def update(self, message: Message) -> Message:
        # Only content/messageType/deletedAt are ever mutated after creation.
        raw = await self._messages.update(
            message.id,
            {
                "content": message.content,
                "message_type": message.message_type.value,
                "deleted_at": message.deleted_at,
            },
        )
        return MessageMapper.to_domain(raw)

    async def find_page(self, conversation_id: str, cursor: str | None, limit: int) -> MessagePage:
        raws = await self._messages.find_page(conversation_id, cursor, limit)
        items = [MessageMapper.to_domain(r) for r in reversed(raws)]
        next_cursor = raws[-1].id if len(raws) == limit and raws else None
        return MessagePage(items=items, next_cursor=next_cursor)

    async def find_last_message(self, conversation_id: str) -> Message | None:
        raw = await self._messages.find_last_message(conversation_id)
        return MessageMapper.to_domain(raw) if raw else None

    async def count_unread(self, conversation_id: str, user_id: str, since: datetime | None) -> int:
        return await self._messages.count_unread(conversation_id, user_id, since)

    async def count_unread_for_user(self, user_id: str) -> int:
        return await self._messages.count_unread_for_user(user_id)

    async def find_last_messages(self, conversation_ids: list[str]) -> dict[str, Message]:
        raws = await self._messages.find_last_messages(conversation_ids)
        return {raw.conversation_id: MessageMapper.to_domain(raw) for raw in raws}

    async def count_unread_for_conversations(
        self, items: list[UnreadSince], user_id: str
    ) -> dict[str, int]:
        rows = await self._messages.count_unread_for_conversations(
            [(i.conversation_id, i.since) for i in items], user_id
        )
        return dict(rows)
