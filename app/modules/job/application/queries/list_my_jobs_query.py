from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.domain.repositories.job_repository import (
    IJobRepository,
    RecruiterJobSearchParams,
)


@dataclass(kw_only=True)
class ListMyJobsInput:
    page: int
    limit: int
    status: str | None = None


@dataclass
class ListMyJobsResult:
    jobs: list[JobResponseDto]
    total: int
    page: int
    limit: int


class ListMyJobsQuery(Query[ListMyJobsResult]):
    def __init__(self, recruiter_id: str, input: ListMyJobsInput) -> None:
        self.recruiter_id = recruiter_id
        self.input = input


@query_handler(ListMyJobsQuery)
class ListMyJobsHandler(IQueryHandler[ListMyJobsQuery, ListMyJobsResult]):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def execute(self, query: ListMyJobsQuery) -> ListMyJobsResult:
        input = query.input
        result = await self._jobs.find_all_by_recruiter_paginated(
            RecruiterJobSearchParams(
                recruiter_id=query.recruiter_id,
                page=input.page,
                limit=input.limit,
                status=input.status,
            )
        )
        return ListMyJobsResult(
            jobs=JobResponseMapper.to_dto_list(result.jobs),
            total=result.total,
            page=input.page,
            limit=input.limit,
        )
