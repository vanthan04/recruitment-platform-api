from __future__ import annotations

from app.modules.application.application.ports.job_lookup_port import (
    IJobLookupPort,
    JobLookupResult,
)
from app.modules.job.domain.repositories.job_repository import IJobRepository


class JobLookupAdapter(IJobLookupPort):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def find_by_id(self, job_id: str) -> JobLookupResult | None:
        job = await self._jobs.find_by_id(job_id)
        if job is None:
            return None
        return JobLookupResult(
            id=job.id,
            title=job.title,
            posted_by_id=job.posted_by_id,
            is_open=job.is_open,
            is_expired=job.is_expired,
            is_deleted=job.is_deleted,
            view_count=job.view_count,
        )
