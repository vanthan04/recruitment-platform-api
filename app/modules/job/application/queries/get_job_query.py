from __future__ import annotations

import asyncio
import logging

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.domain.exceptions.job_exceptions import JobNotFoundException
from app.modules.job.domain.repositories.job_repository import IJobRepository

logger = logging.getLogger("GetJobHandler")

# Strong references so fire-and-forget tasks are not garbage-collected mid-flight.
_background_tasks: set[asyncio.Task[None]] = set()


class GetJobQuery(Query[JobResponseDto]):
    def __init__(self, job_id: str) -> None:
        self.job_id = job_id


@query_handler(GetJobQuery)
class GetJobHandler(IQueryHandler[GetJobQuery, JobResponseDto]):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def execute(self, query: GetJobQuery) -> JobResponseDto:
        job = await self._jobs.find_by_id(query.job_id)
        if job is None:
            raise JobNotFoundException(query.job_id)

        # Fire-and-forget: the view count is analytics data and must not block the response.
        task = asyncio.create_task(self._increment_views(query.job_id))
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)

        return JobResponseMapper.to_dto(job)

    async def _increment_views(self, job_id: str) -> None:
        try:
            await self._jobs.increment_view_count(job_id)
        except Exception:
            logger.exception("Failed to increment job view count")
