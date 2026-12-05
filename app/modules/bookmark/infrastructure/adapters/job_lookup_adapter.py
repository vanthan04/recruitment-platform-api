from __future__ import annotations

from app.modules.bookmark.application.ports.job_lookup_port import IJobLookupPort
from app.modules.job.domain.repositories.job_repository import IJobRepository


class JobLookupAdapter(IJobLookupPort):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def exists(self, job_id: str) -> bool:
        return await self._jobs.find_by_id(job_id) is not None
