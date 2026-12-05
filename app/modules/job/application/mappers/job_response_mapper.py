from __future__ import annotations

from app.modules.job.application.dto.job_response_dto import (
    JobCategoryDto,
    JobCompanyDto,
    JobResponseDto,
    JobSkillDto,
)
from app.modules.job.domain.entities.job import Job


class JobResponseMapper:
    @staticmethod
    def to_dto(job: Job) -> JobResponseDto:
        company, category = job.company, job.category
        return JobResponseDto(
            id=job.id,
            title=job.title,
            description=job.description,
            company_id=job.company_id,
            company=(
                JobCompanyDto(id=company.id, name=company.name, logo_url=company.logo_url)
                if company
                else None
            ),
            category_id=job.category_id,
            category=(
                JobCategoryDto(id=category.id, name=category.name, slug=category.slug)
                if category
                else None
            ),
            location=job.location,
            address=job.address,
            employment_type=job.employment_type.value,
            work_mode=job.work_mode.value,
            level=job.level.value if job.level else None,
            status=job.status.value,
            view_count=job.view_count,
            salary_min=job.salary.min,
            salary_max=job.salary.max,
            currency=job.salary.currency or "VND",
            requirements=job.requirements,
            benefits=job.benefits,
            working_hours=job.working_hours,
            expires_at=job.expires_at,
            posted_by_id=job.posted_by_id,
            skills=[JobSkillDto(id=s.id, name=s.name, slug=s.slug) for s in job.skills],
            created_at=job.created_at,
            updated_at=job.updated_at,
        )

    @staticmethod
    def to_dto_list(jobs: list[Job]) -> list[JobResponseDto]:
        return [JobResponseMapper.to_dto(j) for j in jobs]
