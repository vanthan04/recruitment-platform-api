from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class StoredRefreshToken:
    id: str
    user_id: str
    token_hash: str
    expires_at: datetime
    revoked_at: datetime | None


class IRefreshTokenRepositoryPort(ABC):
    @abstractmethod
    async def create(self, user_id: str, token_hash: str, expires_at: datetime) -> None: ...

    @abstractmethod
    async def find_valid_by_hash(self, token_hash: str) -> StoredRefreshToken | None: ...

    @abstractmethod
    async def revoke_by_hash(self, user_id: str, token_hash: str) -> None: ...

    @abstractmethod
    async def revoke_all_for_user(self, user_id: str) -> None: ...

    @abstractmethod
    async def delete_expired(self, before: datetime) -> int:
        """Purges rows past their expiry — called by the daily cleanup cron."""
