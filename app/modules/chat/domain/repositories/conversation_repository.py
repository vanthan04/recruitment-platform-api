from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.conversation_member import ConversationMember


@dataclass(frozen=True)
class ConversationListRow:
    conversation: Conversation
    membership: ConversationMember
    """The requesting user's own membership."""
    other_membership: ConversationMember | None
    """The other participant's — source of their ``last_read_at`` ("seen" receipt)."""


@dataclass(frozen=True)
class PaginatedConversationRows:
    items: list[ConversationListRow]
    total: int


@dataclass(frozen=True)
class FindOrCreateConversationResult:
    conversation: Conversation
    created: bool


class IConversationRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> Conversation | None: ...

    @abstractmethod
    async def find_by_application_id(self, application_id: str) -> Conversation | None: ...

    @abstractmethod
    async def find_or_create_for_application(
        self, conversation: Conversation, members: list[ConversationMember]
    ) -> FindOrCreateConversationResult:
        """Idempotent, race-safe find-or-create keyed by the unique applicationId."""

    @abstractmethod
    async def find_many_for_user(
        self, user_id: str, page: int, limit: int
    ) -> PaginatedConversationRows: ...

    @abstractmethod
    async def find_membership(
        self, conversation_id: str, user_id: str
    ) -> ConversationMember | None: ...

    @abstractmethod
    async def mark_member_read(self, conversation_id: str, user_id: str, at: datetime) -> None: ...
