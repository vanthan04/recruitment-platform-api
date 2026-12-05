from __future__ import annotations

import logging

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.job.domain.repositories.job_repository import IJobRepository

logger = logging.getLogger("CloseExpiredJobsHandler")


class CloseExpiredJobsCommand(Command[None]):
    """Dispatched by the hourly cron (``jobs/close_expired_jobs_cron.py``)."""


@command_handler(CloseExpiredJobsCommand)
class CloseExpiredJobsHandler(ICommandHandler[CloseExpiredJobsCommand, None]):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def execute(self, command: CloseExpiredJobsCommand) -> None:
        expired_jobs = await self._jobs.find_expired_open_jobs()

        for job in expired_jobs:
            job.close()
            await self._jobs.update(job)

        if expired_jobs:
            logger.info("Closed %d expired job(s)", len(expired_jobs))
