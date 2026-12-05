from __future__ import annotations

from abc import ABC, abstractmethod


class IJobLookupPort(ABC):
    """What the bookmark module needs from the job module."""

    @abstractmethod
    async def exists(self, job_id: str) -> bool: ...
