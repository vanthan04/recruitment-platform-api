from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ChatUserLookupResult:
    id: str
    full_name: str
    avatar_url: str | None
    role: str


class IChatUserLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, user_id: str) -> ChatUserLookupResult | None: ...

    @abstractmethod
    async def find_many_by_ids(self, user_ids: list[str]) -> dict[str, ChatUserLookupResult]: ...
