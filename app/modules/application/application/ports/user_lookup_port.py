from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ApplicationUserLookupResult:
    id: str
    full_name: str
    avatar_url: str | None


@dataclass(frozen=True, kw_only=True)
class ApplicationCandidateContact:
    id: str
    email: str
    full_name: str


class IApplicationUserLookupPort(ABC):
    """Narrow port for what the application module needs from the user module:
    just enough to show "who applied" on the recruiter's application list."""

    @abstractmethod
    async def find_by_id(self, user_id: str) -> ApplicationUserLookupResult | None: ...

    @abstractmethod
    async def find_many_by_ids(self, user_ids: list[str]) -> dict[str, ApplicationUserLookupResult]:
        """One batched lookup instead of N, keyed by user id."""

    @abstractmethod
    async def find_contact_by_id(self, user_id: str) -> ApplicationCandidateContact | None:
        """Where to email the candidate (the confirmation after applying)."""
