from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.domain.exceptions.job_exceptions import JobNotFoundException
from app.modules.job.domain.repositories.job_repository import IJobRepository


class ReopenJobCommand(Command[JobResponseDto]):
    def __init__(self, recruiter_id: str, job_id: str) -> None:
        self.recruiter_id = recruiter_id
        self.job_id = job_id


@command_handler(ReopenJobCommand)
class ReopenJobHandler(ICommandHandler[ReopenJobCommand, JobResponseDto]):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def execute(self, command: ReopenJobCommand) -> JobResponseDto:
        job = await self._jobs.find_by_id(command.job_id)
        if job is None:
            raise JobNotFoundException(command.job_id)

        job.ensure_owner(command.recruiter_id)
        job.reopen()

        updated = await self._jobs.update(job)
        return JobResponseMapper.to_dto(updated)
