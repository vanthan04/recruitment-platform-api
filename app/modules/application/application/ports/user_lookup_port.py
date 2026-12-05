from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ApplicationUserLookupResult:
    id: str
    full_name: str
    avatar_url: str | None


class IApplicationUserLookupPort(ABC):
    """Narrow port for what the application module needs from the user module:
    just enough to show "who applied" on the recruiter's application list."""

    @abstractmethod
    async def find_by_id(self, user_id: str) -> ApplicationUserLookupResult | None: ...

    @abstractmethod
    async def find_many_by_ids(self, user_ids: list[str]) -> dict[str, ApplicationUserLookupResult]:
        """One batched lookup instead of N, keyed by user id."""
