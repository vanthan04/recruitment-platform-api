from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.domain.unset import UNSET
from app.modules.job.application.commands.skill_validation import dedupe, ensure_skills_exist
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.domain.entities.job import JobDetailsUpdate
from app.modules.job.domain.exceptions.job_exceptions import (
    JobCategoryNotFoundException,
    JobNotFoundException,
)
from app.modules.job.domain.repositories.job_repository import IJobRepository


@dataclass(kw_only=True)
class UpdateJobInput(JobDetailsUpdate):
    """Only the fields the client sent are set; everything else is ``UNSET``.

    Unlike the NestJS ``PartialType(CreateJobDto)``, no create-time defaults
    leak in: a PATCH without employmentType/workMode/currency leaves them as
    they are instead of resetting them to FULL_TIME/ONSITE/VND."""

    skill_ids: list[str] | None = UNSET


class UpdateJobCommand(Command[JobResponseDto]):
    def __init__(self, recruiter_id: str, job_id: str, input: UpdateJobInput) -> None:
        self.recruiter_id = recruiter_id
        self.job_id = job_id
        self.input = input


@command_handler(UpdateJobCommand)
class UpdateJobHandler(ICommandHandler[UpdateJobCommand, JobResponseDto]):
    def __init__(
        self,
        job_repository: IJobRepository,
        category_lookup: ICategoryLookupPort,
        skill_lookup: ISkillLookupPort,
    ) -> None:
        self._jobs = job_repository
        self._categories = category_lookup
        self._skills = skill_lookup

    async def execute(self, command: UpdateJobCommand) -> JobResponseDto:
        input = command.input
        job = await self._jobs.find_by_id(command.job_id)
        if job is None:
            raise JobNotFoundException(command.job_id)

        job.ensure_owner(command.recruiter_id)

        if input.category_id and not await self._categories.exists(input.category_id):
            raise JobCategoryNotFoundException(input.category_id)

        skill_ids: list[str] | None = None
        if input.skill_ids is not UNSET:
            # An explicit null clears the tags, as `new Set(null)` did.
            skill_ids = dedupe(input.skill_ids or [])
            await ensure_skills_exist(self._skills, skill_ids)

        job.update_details(input)

        updated = await self._jobs.update(job, skill_ids)
        return JobResponseMapper.to_dto(updated)
