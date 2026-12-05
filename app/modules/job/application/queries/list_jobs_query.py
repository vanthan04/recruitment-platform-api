from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.domain.repositories.job_repository import IJobRepository, JobSearchParams


@dataclass
class ListJobsResult:
    jobs: list[JobResponseDto]
    total: int
    page: int
    limit: int


class ListJobsQuery(Query[ListJobsResult]):
    def __init__(self, input: JobSearchParams) -> None:
        self.input = input


@query_handler(ListJobsQuery)
class ListJobsHandler(IQueryHandler[ListJobsQuery, ListJobsResult]):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def execute(self, query: ListJobsQuery) -> ListJobsResult:
        result = await self._jobs.find_all_paginated(query.input)
        return ListJobsResult(
            jobs=JobResponseMapper.to_dto_list(result.jobs),
            total=result.total,
            page=query.input.page,
            limit=query.input.limit,
        )
