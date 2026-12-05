from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import selectinload

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import (
    ConversationMemberModel,
    ConversationModel,
    MessageAttachmentModel,
    MessageModel,
)
from app.common.utils.time import utcnow

_WITH_ATTACHMENTS = selectinload(MessageModel.attachments)


def _since_clause(conversation_id: str, since: datetime | None):  # type: ignore[no-untyped-def]
    clause = MessageModel.conversation_id == conversation_id
    return and_(clause, MessageModel.created_at > since) if since else clause


class MessageSqlAlchemyRepository:
    """Raw access to messages / message_attachments (MessagePrismaRepository)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> MessageModel | None:
        stmt = select(MessageModel).where(MessageModel.id == id).options(_WITH_ATTACHMENTS)
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def find_by_conversation_id_and_client_message_id(
        self, conversation_id: str, client_message_id: str
    ) -> MessageModel | None:
        stmt = (
            select(MessageModel)
            .where(
                MessageModel.conversation_id == conversation_id,
                MessageModel.client_message_id == client_message_id,
            )
            .options(_WITH_ATTACHMENTS)
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def create_and_touch_conversation(
        self, data: dict[str, Any], attachments_data: list[dict[str, Any]]
    ) -> MessageModel:
        """Creates the message and bumps the conversation's lastMessageAt to the
        message's own createdAt in one transaction."""
        async with self._db.transaction() as s:
            now = utcnow()
            message = MessageModel(created_at=now, updated_at=now, **data)
            s.add(message)
            await s.flush()
            for attachment in attachments_data:
                s.add(MessageAttachmentModel(message_id=message.id, created_at=now, **attachment))
            await s.execute(
                update(ConversationModel)
                .where(ConversationModel.id == message.conversation_id)
                .values(last_message_at=message.created_at, updated_at=now)
            )
            await s.flush()
            stmt = (
                select(MessageModel).where(MessageModel.id == message.id).options(_WITH_ATTACHMENTS)
            )
            return (await s.scalars(stmt.execution_options(populate_existing=True))).one()

    async def update(self, id: str, data: dict[str, Any]) -> MessageModel:
        async with self._db.transaction() as s:
            result = await s.execute(
                update(MessageModel)
                .where(MessageModel.id == id)
                .values(**data, updated_at=utcnow())
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Message {id} not found")
            stmt = select(MessageModel).where(MessageModel.id == id).options(_WITH_ATTACHMENTS)
            return (await s.scalars(stmt.execution_options(populate_existing=True))).one()

    async def find_page(
        self, conversation_id: str, cursor_message_id: str | None, limit: int
    ) -> list[MessageModel]:
        """Rows newest-first (descending createdAt), at most ``limit``."""
        async with self._db.session() as s:
            cursor = await s.get(MessageModel, cursor_message_id) if cursor_message_id else None
            conditions = [MessageModel.conversation_id == conversation_id]
            if cursor is not None:
                conditions.append(MessageModel.created_at < cursor.created_at)
            stmt = (
                select(MessageModel)
                .where(*conditions)
                .options(_WITH_ATTACHMENTS)
                .order_by(MessageModel.created_at.desc())
                .limit(limit)
            )
            return list((await s.scalars(stmt)).all())

    async def find_last_message(self, conversation_id: str) -> MessageModel | None:
        stmt = (
            select(MessageModel)
            .where(MessageModel.conversation_id == conversation_id)
            .options(_WITH_ATTACHMENTS)
            .order_by(MessageModel.created_at.desc())
            .limit(1)
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def count_unread(self, conversation_id: str, user_id: str, since: datetime | None) -> int:
        stmt = (
            select(func.count())
            .select_from(MessageModel)
            .where(
                _since_clause(conversation_id, since),
                MessageModel.sender_id != user_id,
                # A message its sender took back is no longer something to read.
                MessageModel.deleted_at.is_(None),
            )
        )
        async with self._db.session() as s:
            return await s.scalar(stmt) or 0

    async def count_unread_for_user(self, user_id: str) -> int:
        """Total unread across every conversation the user is a member of: their
        memberships (each with its own lastReadAt), then one count over all."""
        async with self._db.session() as s:
            memberships = (
                await s.execute(
                    select(
                        ConversationMemberModel.conversation_id,
                        ConversationMemberModel.last_read_at,
                    ).where(ConversationMemberModel.user_id == user_id)
                )
            ).all()
            if not memberships:
                return 0
            stmt = (
                select(func.count())
                .select_from(MessageModel)
                .where(
                    MessageModel.sender_id != user_id,
                    MessageModel.deleted_at.is_(None),
                    or_(*(_since_clause(cid, since) for cid, since in memberships)),
                )
            )
            return await s.scalar(stmt) or 0

    async def find_last_messages(self, conversation_ids: list[str]) -> list[MessageModel]:
        """One row per conversationId — the newest message in it (DISTINCT ON)."""
        if not conversation_ids:
            return []
        stmt = (
            select(MessageModel)
            .where(MessageModel.conversation_id.in_(conversation_ids))
            .options(_WITH_ATTACHMENTS)
            .order_by(MessageModel.conversation_id.asc(), MessageModel.created_at.desc())
            .distinct(MessageModel.conversation_id)
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def count_unread_for_conversations(
        self, items: list[tuple[str, datetime | None]], user_id: str
    ) -> list[tuple[str, int]]:
        """One grouped query for all conversations, each with its own ``since``."""
        if not items:
            return []
        stmt = (
            select(MessageModel.conversation_id, func.count())
            .where(
                MessageModel.sender_id != user_id,
                MessageModel.deleted_at.is_(None),
                or_(*(_since_clause(cid, since) for cid, since in items)),
            )
            .group_by(MessageModel.conversation_id)
        )
        async with self._db.session() as s:
            return [(cid, count) for cid, count in (await s.execute(stmt)).all()]
