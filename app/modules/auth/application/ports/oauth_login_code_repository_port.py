from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class StoredOauthLoginCode:
    id: str
    user_id: str
    code_hash: str
    expires_at: datetime
    used_at: datetime | None


class IOauthLoginCodeRepositoryPort(ABC):
    @abstractmethod
    async def create(self, user_id: str, code_hash: str, expires_at: datetime) -> None: ...

    @abstractmethod
    async def find_valid_by_hash(self, code_hash: str) -> StoredOauthLoginCode | None: ...

    @abstractmethod
    async def mark_used(self, id: str) -> None: ...
