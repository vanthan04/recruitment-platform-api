from __future__ import annotations

from datetime import datetime

from app.modules.job.domain.repositories.job_repository import IJobRepository, JobSearchParams
from app.modules.job_alert.application.ports.job_search_port import (
    IJobAlertJobSearchPort,
    JobDigestItem,
    JobDigestResult,
    JobSearchFilters,
)

# How many jobs the digest body lists. ``total`` comes from the query itself,
# so a search with more new jobs than this still reports the real count.
DIGEST_DISPLAY_LIMIT = 50


class JobAlertJobSearchAdapter(IJobAlertJobSearchPort):
    def __init__(self, job_repository: IJobRepository) -> None:
        self._jobs = job_repository

    async def find_recent_matching_jobs(
        self, filters: JobSearchFilters, since: datetime
    ) -> JobDigestResult:
        result = await self._jobs.find_all_paginated(
            JobSearchParams(
                page=1,
                limit=DIGEST_DISPLAY_LIMIT,
                keyword=filters.keyword,
                location=filters.location,
                employment_type=filters.employment_type,
                work_mode=filters.work_mode,
                category_id=filters.category_id,
                created_after=since,
            )
        )
        return JobDigestResult(
            items=[
                JobDigestItem(
                    title=job.title,
                    location=job.location,
                    company_name=job.company.name if job.company else None,
                )
                for job in result.jobs
            ],
            total=result.total,
        )
