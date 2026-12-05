from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.modules.application.domain.value_objects.application_status import ApplicationStatus


@dataclass(frozen=True, kw_only=True)
class CreateApplicationStatusHistoryInput:
    application_id: str
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    changed_by_id: str | None
    note: str | None


@dataclass(frozen=True, kw_only=True)
class ApplicationStatusHistoryEntry:
    id: str
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    note: str | None
    changed_by_id: str | None
    created_at: datetime


class IApplicationStatusHistoryRepository(ABC):
    """Append-only audit log of JobApplication status changes."""

    @abstractmethod
    async def create(self, input: CreateApplicationStatusHistoryInput) -> None: ...

    @abstractmethod
    async def find_by_application_id(
        self, application_id: str
    ) -> list[ApplicationStatusHistoryEntry]:
        """Oldest first."""
