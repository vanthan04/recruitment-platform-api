from __future__ import annotations

from abc import ABC, abstractmethod


class IUserLookupPort(ABC):
    """What the job module needs from the user module: the recruiter's company."""

    @abstractmethod
    async def get_recruiter_company_id(self, user_id: str) -> str | None: ...
