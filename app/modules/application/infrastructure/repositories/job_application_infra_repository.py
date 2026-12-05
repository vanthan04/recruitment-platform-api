from __future__ import annotations

from app.common.database.models import JobApplicationModel
from app.modules.application.domain.entities.job_application import JobApplication
from app.modules.application.domain.repositories.application_status_history_repository import (
    CreateApplicationStatusHistoryInput,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
    PaginatedApplications,
)
from app.modules.application.infrastructure.persistence.mappers.job_application_mapper import (
    JobApplicationMapper,
)
from app.modules.application.infrastructure.persistence.sqlalchemy.job_application_sqlalchemy_repository import (  # noqa: E501
    JobApplicationSqlAlchemyRepository,
)


class JobApplicationInfraRepository(IJobApplicationRepository):
    def __init__(self, application_sqlalchemy: JobApplicationSqlAlchemyRepository) -> None:
        self._applications = application_sqlalchemy

    async def find_by_id(self, id: str) -> JobApplication | None:
        raw = await self._applications.find_by_id(id)
        return JobApplicationMapper.to_domain(raw) if raw else None

    async def find_by_user_id_and_job_id(self, user_id: str, job_id: str) -> JobApplication | None:
        raw = await self._applications.find_by_user_id_and_job_id(user_id, job_id)
        return JobApplicationMapper.to_domain(raw) if raw else None

    async def find_by_ids(self, ids: list[str]) -> list[JobApplication]:
        if not ids:
            return []
        return [
            JobApplicationMapper.to_domain(r) for r in await self._applications.find_by_ids(ids)
        ]

    async def find_all_by_job_id(
        self, job_id: str, *, skip: int, take: int
    ) -> PaginatedApplications:
        raws, total = await self._applications.find_all_paginated(
            JobApplicationModel.job_id == job_id, skip=skip, take=take
        )
        return PaginatedApplications([JobApplicationMapper.to_domain(r) for r in raws], total)

    async def find_all_by_user_id(
        self, user_id: str, *, skip: int, take: int
    ) -> PaginatedApplications:
        raws, total = await self._applications.find_all_paginated(
            JobApplicationModel.user_id == user_id, skip=skip, take=take
        )
        return PaginatedApplications([JobApplicationMapper.to_domain(r) for r in raws], total)

    async def save(self, application: JobApplication) -> JobApplication:
        raw = await self._applications.create(JobApplicationMapper.to_persistence(application))
        return JobApplicationMapper.to_domain(raw)

    async def update(self, application: JobApplication) -> JobApplication:
        raw = await self._applications.update(
            application.id, JobApplicationMapper.to_persistence(application)
        )
        return JobApplicationMapper.to_domain(raw)

    async def update_with_status_history(
        self, application: JobApplication, history: CreateApplicationStatusHistoryInput
    ) -> JobApplication:
        raw = await self._applications.update_with_history(
            application.id,
            JobApplicationMapper.to_persistence(application),
            {
                "application_id": history.application_id,
                "from_status": history.from_status.value if history.from_status else None,
                "to_status": history.to_status.value,
                "changed_by_id": history.changed_by_id,
                "note": history.note,
            },
        )
        return JobApplicationMapper.to_domain(raw)

    async def count_by_job_id_grouped_by_status(self, job_id: str) -> dict[str, int]:
        return dict(await self._applications.count_by_job_id_grouped_by_status(job_id))
