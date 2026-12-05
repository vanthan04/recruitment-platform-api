from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from app.modules.cv.domain.entities.cv import Cv


class ICvRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> Cv | None:
        """A CV that is not soft-deleted, or ``None``."""

    @abstractmethod
    async def find_all_by_user_id(self, user_id: str) -> list[Cv]:
        """The user's non-deleted CVs, most recently updated first."""

    @abstractmethod
    async def find_soft_deleted_before(self, cutoff: datetime) -> list[Cv]:
        """Soft-deleted rows past ``cutoff``: for the retention-purge cron, the
        one caller that needs to see past the usual "not deleted" filter."""

    @abstractmethod
    async def save(self, cv: Cv) -> Cv: ...

    @abstractmethod
    async def update(self, cv: Cv) -> Cv: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...

    @abstractmethod
    async def soft_delete(self, id: str) -> None: ...

    @abstractmethod
    async def has_recruiter_access(self, cv_id: str, recruiter_id: str) -> bool:
        """True if ``recruiter_id`` posted a job that an application referencing
        this CV was submitted to (Recruiter -> Job -> JobApplication -> Cv).

        Queries the application/job tables directly rather than through a port:
        the application module already depends on this one, so a port back
        would make the two modules depend on each other."""

    @abstractmethod
    async def has_active_application_reference(self, cv_id: str) -> bool:
        """True if an application that is not HIRED/REJECTED/WITHDRAWN yet
        references this CV. Same direct-query rationale as above."""
