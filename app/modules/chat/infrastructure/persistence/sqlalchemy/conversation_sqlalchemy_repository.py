from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import selectinload

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import ConversationMemberModel, ConversationModel
from app.common.utils.time import utcnow


class ConversationSqlAlchemyRepository:
    """Raw access to conversations / conversation_members (ConversationPrismaRepository)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_id(self, id: str) -> ConversationModel | None:
        async with self._db.session() as s:
            return await s.get(ConversationModel, id)

    async def find_by_application_id(self, application_id: str) -> ConversationModel | None:
        stmt = select(ConversationModel).where(ConversationModel.application_id == application_id)
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def create_with_members(
        self, conversation_data: dict[str, Any], members_data: list[dict[str, Any]]
    ) -> ConversationModel:
        async with self._db.transaction() as s:
            now = utcnow()
            conversation = ConversationModel(created_at=now, updated_at=now, **conversation_data)
            s.add(conversation)
            await s.flush()
            for member in members_data:
                s.add(ConversationMemberModel(conversation_id=conversation.id, **member))
            await s.flush()
            return conversation

    async def find_many_for_user(
        self, user_id: str, skip: int, take: int
    ) -> tuple[list[ConversationModel], int]:
        where = or_(
            ConversationModel.candidate_id == user_id, ConversationModel.recruiter_id == user_id
        )
        stmt = (
            select(ConversationModel)
            .where(where)
            # Both members (always exactly two): the caller's own drives unread
            # counts, the other's lastReadAt drives the "seen" receipt.
            .options(selectinload(ConversationModel.members))
            .order_by(
                ConversationModel.last_message_at.desc().nulls_last(),
                ConversationModel.created_at.desc(),
            )
            .offset(skip)
            .limit(take)
        )
        async with self._db.session() as s:
            rows = list((await s.scalars(stmt)).all())
            total = await s.scalar(select(func.count()).select_from(ConversationModel).where(where))
        return rows, total or 0

    async def find_membership(
        self, conversation_id: str, user_id: str
    ) -> ConversationMemberModel | None:
        stmt = select(ConversationMemberModel).where(
            ConversationMemberModel.conversation_id == conversation_id,
            ConversationMemberModel.user_id == user_id,
        )
        async with self._db.session() as s:
            return (await s.scalars(stmt)).first()

    async def mark_member_read(self, conversation_id: str, user_id: str, at: datetime) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(
                update(ConversationMemberModel)
                .where(
                    ConversationMemberModel.conversation_id == conversation_id,
                    ConversationMemberModel.user_id == user_id,
                )
                .values(last_read_at=at)
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Membership {conversation_id}/{user_id} not found")
