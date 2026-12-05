from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.job.application.commands.skill_validation import dedupe, ensure_skills_exist
from app.modules.job.application.dto.job_response_dto import JobResponseDto
from app.modules.job.application.mappers.job_response_mapper import JobResponseMapper
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.application.ports.user_lookup_port import IUserLookupPort
from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.exceptions.job_exceptions import (
    CompanyProfileRequiredException,
    JobCategoryNotFoundException,
)
from app.modules.job.domain.repositories.job_repository import IJobRepository
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_level import JobLevel
from app.modules.job.domain.value_objects.salary_range import SalaryRange
from app.modules.job.domain.value_objects.work_mode import WorkMode


@dataclass(kw_only=True)
class CreateJobInput:
    title: str
    description: str
    location: str
    address: str | None = None
    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
    level: JobLevel | None = None
    category_id: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str | None = None
    requirements: list[str] | None = None
    benefits: list[str] | None = None
    working_hours: list[str] | None = None
    expires_at: datetime | None = None
    skill_ids: list[str] = field(default_factory=list)


class CreateJobCommand(Command[JobResponseDto]):
    def __init__(self, recruiter_id: str, input: CreateJobInput) -> None:
        self.recruiter_id = recruiter_id
        self.input = input


@command_handler(CreateJobCommand)
class CreateJobHandler(ICommandHandler[CreateJobCommand, JobResponseDto]):
    def __init__(
        self,
        job_repository: IJobRepository,
        user_lookup: IUserLookupPort,
        category_lookup: ICategoryLookupPort,
        skill_lookup: ISkillLookupPort,
    ) -> None:
        self._jobs = job_repository
        self._users = user_lookup
        self._categories = category_lookup
        self._skills = skill_lookup

    async def execute(self, command: CreateJobCommand) -> JobResponseDto:
        input = command.input
        company_id = await self._users.get_recruiter_company_id(command.recruiter_id)
        if not company_id:
            raise CompanyProfileRequiredException()

        if input.category_id and not await self._categories.exists(input.category_id):
            raise JobCategoryNotFoundException(input.category_id)

        skill_ids = dedupe(input.skill_ids or [])
        await ensure_skills_exist(self._skills, skill_ids)

        job = Job(
            title=input.title,
            description=input.description,
            company_id=company_id,
            category_id=input.category_id,
            location=input.location,
            address=input.address,
            employment_type=input.employment_type or EmploymentType.FULL_TIME,
            work_mode=input.work_mode or WorkMode.ONSITE,
            level=input.level,
            salary=SalaryRange(input.salary_min, input.salary_max, input.currency or "VND"),
            requirements=input.requirements or [],
            benefits=input.benefits or [],
            working_hours=input.working_hours or [],
            expires_at=input.expires_at,
            posted_by_id=command.recruiter_id,
        )

        # Auto-open the job on creation.
        job.open()

        saved = await self._jobs.save(job, skill_ids or None)
        return JobResponseMapper.to_dto(saved)
