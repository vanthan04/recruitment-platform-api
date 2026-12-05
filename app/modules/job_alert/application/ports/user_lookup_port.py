from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class UserEmailLookupResult:
    email: str


class IJobAlertUserLookupPort(ABC):
    @abstractmethod
    async def find_by_id(self, user_id: str) -> UserEmailLookupResult | None: ...
