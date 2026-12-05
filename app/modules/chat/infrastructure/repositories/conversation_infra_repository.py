from __future__ import annotations

from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.common.database.errors import is_unique_violation
from app.common.utils.pagination import normalize_pagination
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.conversation_member import ConversationMember
from app.modules.chat.domain.repositories.conversation_repository import (
    ConversationListRow,
    FindOrCreateConversationResult,
    IConversationRepository,
    PaginatedConversationRows,
)
from app.modules.chat.infrastructure.persistence.mappers.conversation_mapper import (
    ConversationMapper,
    ConversationMemberMapper,
)
from app.modules.chat.infrastructure.persistence.sqlalchemy.conversation_sqlalchemy_repository import (  # noqa: E501
    ConversationSqlAlchemyRepository,
)


class ConversationInfraRepository(IConversationRepository):
    def __init__(self, conversation_sqlalchemy: ConversationSqlAlchemyRepository) -> None:
        self._conversations = conversation_sqlalchemy

    async def find_by_id(self, id: str) -> Conversation | None:
        raw = await self._conversations.find_by_id(id)
        return ConversationMapper.to_domain(raw) if raw else None

    async def find_by_application_id(self, application_id: str) -> Conversation | None:
        raw = await self._conversations.find_by_application_id(application_id)
        return ConversationMapper.to_domain(raw) if raw else None

    async def find_or_create_for_application(
        self, conversation: Conversation, members: list[ConversationMember]
    ) -> FindOrCreateConversationResult:
        existing = await self._conversations.find_by_application_id(conversation.application_id)
        if existing is not None:
            return FindOrCreateConversationResult(
                conversation=ConversationMapper.to_domain(existing), created=False
            )

        members_data = []
        for member in members:
            data = ConversationMemberMapper.to_persistence(member)
            data.pop("conversation_id")  # set by the parent row
            members_data.append(data)
        try:
            raw = await self._conversations.create_with_members(
                ConversationMapper.to_persistence(conversation), members_data
            )
        except IntegrityError as error:
            # Two concurrent requests both passed the lookup above — the unique
            # applicationId constraint is the real guard.
            if not is_unique_violation(error):
                raise
            raw = await self._conversations.find_by_application_id(conversation.application_id)
            return FindOrCreateConversationResult(
                conversation=ConversationMapper.to_domain(raw),
                created=False,  # type: ignore[arg-type]
            )
        return FindOrCreateConversationResult(
            conversation=ConversationMapper.to_domain(raw), created=True
        )

    async def find_many_for_user(
        self, user_id: str, page: int, limit: int
    ) -> PaginatedConversationRows:
        # As in Nest: skip from the normalized page, but take the limit as given.
        skip = normalize_pagination(page, limit).skip
        rows, total = await self._conversations.find_many_for_user(user_id, skip, limit)
        items = []
        for raw in rows:
            mine = next((m for m in raw.members if m.user_id == user_id), None)
            other = next((m for m in raw.members if m.user_id != user_id), None)
            items.append(
                ConversationListRow(
                    conversation=ConversationMapper.to_domain(raw),
                    membership=ConversationMemberMapper.to_domain(mine),  # type: ignore[arg-type]
                    other_membership=ConversationMemberMapper.to_domain(other) if other else None,
                )
            )
        return PaginatedConversationRows(items=items, total=total)

    async def find_membership(
        self, conversation_id: str, user_id: str
    ) -> ConversationMember | None:
        raw = await self._conversations.find_membership(conversation_id, user_id)
        return ConversationMemberMapper.to_domain(raw) if raw else None

    async def mark_member_read(self, conversation_id: str, user_id: str, at: datetime) -> None:
        await self._conversations.mark_member_read(conversation_id, user_id, at)
