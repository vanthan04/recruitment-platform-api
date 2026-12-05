from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.common.enums.verification_token_type import VerificationTokenType


@dataclass(frozen=True)
class StoredVerificationToken:
    id: str
    user_id: str
    type: VerificationTokenType
    token_hash: str
    expires_at: datetime
    used_at: datetime | None


class IVerificationTokenRepositoryPort(ABC):
    @abstractmethod
    async def create(
        self, user_id: str, type: VerificationTokenType, token_hash: str, expires_at: datetime
    ) -> None: ...

    @abstractmethod
    async def find_valid_by_hash_and_type(
        self, token_hash: str, type: VerificationTokenType
    ) -> StoredVerificationToken | None: ...

    @abstractmethod
    async def mark_used(self, id: str) -> None: ...

    @abstractmethod
    async def delete_expired_or_used(self, before: datetime) -> int:
        """Purges expired-or-used rows — called by the daily cleanup cron."""
