from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.repositories.application_status_history_repository import (
    CreateApplicationStatusHistoryInput,
)


@dataclass
class PaginatedApplications:
    applications: list[JobApplication]
    total: int


class IJobApplicationRepository(ABC):
    @abstractmethod
    async def find_by_id(self, id: str) -> JobApplication | None: ...

    @abstractmethod
    async def find_by_ids(self, ids: list[str]) -> list[JobApplication]: ...

    @abstractmethod
    async def find_by_user_id_and_job_id(
        self, user_id: str, job_id: str
    ) -> JobApplication | None: ...

    @abstractmethod
    async def find_all_by_job_id(
        self, job_id: str, *, skip: int, take: int
    ) -> PaginatedApplications:
        """Newest first."""

    @abstractmethod
    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedApplications:
        """Newest first."""

    @abstractmethod
    async def save(self, application: JobApplication) -> JobApplication: ...

    @abstractmethod
    async def update(self, application: JobApplication) -> JobApplication: ...

    @abstractmethod
    async def update_with_status_history(
        self, application: JobApplication, history: CreateApplicationStatusHistoryInput
    ) -> JobApplication:
        """Persists a status change and its audit-history entry atomically. Use
        this (not ``update`` plus a separate history write) for every status
        transition, so a mid-write failure can never leave one without the other."""

    @abstractmethod
    async def count_by_job_id_grouped_by_status(self, job_id: str) -> dict[str, int]: ...
