from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ChatApplicationLookupResult:
    id: str
    status: str
    user_id: str
    job_id: str


class IChatApplicationLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, application_id: str) -> ChatApplicationLookupResult | None: ...

    @abstractmethod
    async def find_many_by_ids(
        self, application_ids: list[str]
    ) -> dict[str, ChatApplicationLookupResult]: ...
