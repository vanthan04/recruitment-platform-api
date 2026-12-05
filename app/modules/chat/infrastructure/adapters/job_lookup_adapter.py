from __future__ import annotations

from app.modules.chat.application.ports.job_lookup_port import (
    ChatJobLookupResult,
    IChatJobLookupPort,
)
from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.repositories.job_repository import IJobRepository


def _to_result(job: Job) -> ChatJobLookupResult:
    return ChatJobLookupResult(
        id=job.id, title=job.title, posted_by_id=job.posted_by_id, company_id=job.company_id
    )


class ChatJobLookupAdapter(IChatJobLookupPort):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def find_by_id(self, job_id: str) -> ChatJobLookupResult | None:
        job = await self._jobs.find_by_id(job_id)
        return _to_result(job) if job else None

    async def find_many_by_ids(self, job_ids: list[str]) -> dict[str, ChatJobLookupResult]:
        jobs = await self._jobs.find_by_ids(list(dict.fromkeys(job_ids)))
        return {job.id: _to_result(job) for job in jobs}
