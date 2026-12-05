from __future__ import annotations

from typing import Any

from app.common.database.models import JobModel
from app.modules.job.domain.entities.job import Job
from app.modules.job.domain.value_objects.employment_type import EmploymentType
from app.modules.job.domain.value_objects.job_level import JobLevel
from app.modules.job.domain.value_objects.job_status import JobStatus
from app.modules.job.domain.value_objects.salary_range import SalaryRange
from app.modules.job.domain.value_objects.work_mode import WorkMode


class JobMapper:
    """Only ever sees the job's own columns: company/category/skill summaries are
    attached afterwards by JobInfraRepository through the lookup ports."""

    @staticmethod
    def to_domain(raw: JobModel) -> Job:
        return Job(
            id=raw.id,
            title=raw.title,
            description=raw.description,
            company_id=raw.company_id,
            category_id=raw.category_id,
            location=raw.location,
            address=raw.address,
            employment_type=EmploymentType(raw.employment_type),
            work_mode=WorkMode(raw.work_mode),
            level=JobLevel(raw.level) if raw.level else None,
            status=JobStatus(raw.status),
            view_count=raw.view_count,
            salary=SalaryRange(raw.salary_min, raw.salary_max, raw.currency),
            requirements=list(raw.requirements or []),
            benefits=list(raw.benefits or []),
            working_hours=list(raw.working_hours or []),
            expires_at=raw.expires_at,
            posted_by_id=raw.posted_by_id,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
            deleted_at=raw.deleted_at,
        )

    @staticmethod
    def to_persistence(job: Job) -> dict[str, Any]:
        return {
            "title": job.title,
            "description": job.description,
            "company_id": job.company_id,
            "category_id": job.category_id,
            "location": job.location,
            "address": job.address,
            "employment_type": job.employment_type.value,
            "work_mode": job.work_mode.value,
            "level": job.level.value if job.level else None,
            "status": job.status.value,
            "salary_min": job.salary.min,
            "salary_max": job.salary.max,
            "currency": job.salary.currency,
            "requirements": job.requirements,
            "benefits": job.benefits,
            "working_hours": job.working_hours,
            "expires_at": job.expires_at,
            "posted_by_id": job.posted_by_id,
            "deleted_at": job.deleted_at,
        }
