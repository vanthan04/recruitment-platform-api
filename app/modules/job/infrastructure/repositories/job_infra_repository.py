from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy import ColumnElement, exists, or_, select

from app.common.database.models import JobModel, JobSkillModel
from app.common.database.models.job import JobStatusColumn
from app.common.utils.pagination import normalize_pagination
from app.common.utils.time import utcnow
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.company_lookup_port import ICompanyLookupPort
from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.domain.entities.job import CategorySummary, CompanySummary, Job, SkillSummary
from app.modules.job.domain.repositories.job_repository import (
    IJobRepository,
    JobSearchParams,
    PaginatedJobs,
    RecruiterJobSearchParams,
)
from app.modules.job.domain.value_objects.job_sort_option import JobSortOption
from app.modules.job.infrastructure.persistence.mappers.job_mapper import JobMapper
from app.modules.job.infrastructure.persistence.sqlalchemy.job_sqlalchemy_repository import (
    JobSqlAlchemyRepository,
)


def _order_by(sort: JobSortOption | None) -> list[Any]:
    if sort == JobSortOption.SALARY_DESC:
        # Jobs with no salary sort last: a NULL is not the highest salary.
        return [JobModel.salary_max.desc().nulls_last()]
    if sort == JobSortOption.VIEWS_DESC:
        return [JobModel.view_count.desc()]
    return [JobModel.created_at.desc()]


def _contains(column: Any, value: str) -> ColumnElement[bool]:
    """Prisma ``contains`` + ``mode: 'insensitive'``."""
    return column.icontains(value, autoescape=True)


class JobInfraRepository(IJobRepository):
    def __init__(
        self,
        job_sqlalchemy: JobSqlAlchemyRepository,
        company_lookup: ICompanyLookupPort,
        category_lookup: ICategoryLookupPort,
        skill_lookup: ISkillLookupPort,
    ) -> None:
        self._jobs = job_sqlalchemy
        self._companies = company_lookup
        self._categories = category_lookup
        self._skills = skill_lookup

    async def find_by_id(self, id: str) -> Job | None:
        raw = await self._jobs.find_by_id(id)
        if raw is None:
            return None
        return (await self._attach_summaries([JobMapper.to_domain(raw)]))[0]

    async def find_by_ids(self, ids: list[str]) -> list[Job]:
        if not ids:
            return []
        raws = await self._jobs.find_by_ids(ids)
        return await self._attach_summaries([JobMapper.to_domain(r) for r in raws])

    async def find_all_paginated(self, params: JobSearchParams) -> PaginatedJobs:
        p = normalize_pagination(params.page, params.limit)
        where: list[ColumnElement[bool]] = [
            JobModel.deleted_at.is_(None),
            JobModel.status == JobStatusColumn.OPEN,  # only open jobs in general search
            # An expired job is only flipped to CLOSED by the hourly cron; without
            # this it would stay visible (and fail on apply) for up to an hour.
            or_(JobModel.expires_at.is_(None), JobModel.expires_at > utcnow()),
        ]

        if params.keyword:
            # Company names are matched through ICompanyLookupPort, never by
            # querying the company table from this module.
            company_ids = await self._companies.search_ids_by_keyword(params.keyword)
            matches = [
                _contains(JobModel.title, params.keyword),
                _contains(JobModel.description, params.keyword),
            ]
            if company_ids:
                matches.append(JobModel.company_id.in_(company_ids))
            where.append(or_(*matches))

        if params.location:
            where.append(_contains(JobModel.location, params.location))
        if params.employment_type:
            where.append(JobModel.employment_type == params.employment_type)
        if params.work_mode:
            where.append(JobModel.work_mode == params.work_mode)
        if params.salary_min is not None:
            where.append(JobModel.salary_max >= params.salary_min)
        if params.salary_max is not None:
            where.append(JobModel.salary_min <= params.salary_max)
        if params.company_id:
            where.append(JobModel.company_id == params.company_id)
        if params.category_id:
            where.append(JobModel.category_id == params.category_id)
        if params.skill_ids:
            # At least one of the requested skills; stays inside this module.
            where.append(
                exists(
                    select(JobSkillModel.job_id).where(
                        JobSkillModel.job_id == JobModel.id,
                        JobSkillModel.skill_id.in_(params.skill_ids),
                    )
                )
            )
        if params.level:
            where.append(JobModel.level == params.level)
        if params.created_after:
            where.append(JobModel.created_at >= params.created_after)

        raws, total = await self._jobs.find_all_paginated(
            skip=p.skip, take=p.limit, where=where, order_by=_order_by(params.sort)
        )
        jobs = await self._attach_summaries([JobMapper.to_domain(r) for r in raws])
        return PaginatedJobs(jobs=jobs, total=total)

    async def find_all_by_recruiter_paginated(
        self, params: RecruiterJobSearchParams
    ) -> PaginatedJobs:
        p = normalize_pagination(params.page, params.limit)
        where: list[ColumnElement[bool]] = [
            JobModel.posted_by_id == params.recruiter_id,
            JobModel.deleted_at.is_(None),
        ]
        if params.status:
            where.append(JobModel.status == params.status)
        raws, total = await self._jobs.find_all_paginated(skip=p.skip, take=p.limit, where=where)
        jobs = await self._attach_summaries([JobMapper.to_domain(r) for r in raws])
        return PaginatedJobs(jobs=jobs, total=total)

    async def find_expired_open_jobs(self) -> list[Job]:
        # Cron-only: nothing reads company/category/skills, so skip the lookups.
        return [JobMapper.to_domain(r) for r in await self._jobs.find_expired_open()]

    async def save(self, job: Job, skill_ids: list[str] | None = None) -> Job:
        raw = await self._jobs.create(JobMapper.to_persistence(job), skill_ids)
        return (await self._attach_summaries([JobMapper.to_domain(raw)]))[0]

    async def update(self, job: Job, skill_ids: list[str] | None = None) -> Job:
        raw = await self._jobs.update(job.id, JobMapper.to_persistence(job), skill_ids)
        return (await self._attach_summaries([JobMapper.to_domain(raw)]))[0]

    async def delete(self, id: str) -> None:
        await self._jobs.delete(id)

    async def increment_view_count(self, id: str) -> None:
        await self._jobs.increment_view_count(id)

    async def _attach_summaries(self, jobs: list[Job]) -> list[Job]:
        """Batch-attaches company/category/skill summaries: one lookup per unique id."""
        if not jobs:
            return jobs

        companies, categories, links = await asyncio.gather(
            self._companies.find_many_by_ids([j.company_id for j in jobs]),
            self._categories.find_many_by_ids([j.category_id for j in jobs if j.category_id]),
            self._jobs.find_skill_ids_by_job_ids([j.id for j in jobs]),
        )

        skill_ids_by_job: dict[str, list[str]] = {}
        for link in links:
            skill_ids_by_job.setdefault(link.job_id, []).append(link.skill_id)
        skills = await self._skills.find_many_by_ids([link.skill_id for link in links])

        for job in jobs:
            company = companies.get(job.company_id)
            job.company = (
                CompanySummary(id=company.id, name=company.name, logo_url=company.logo_url)
                if company
                else None
            )
            category = categories.get(job.category_id) if job.category_id else None
            job.category = (
                CategorySummary(id=category.id, name=category.name, slug=category.slug)
                if category
                else None
            )
            job.skills = [
                SkillSummary(id=s.id, name=s.name, slug=s.slug)
                for s in (skills.get(sid) for sid in skill_ids_by_job.get(job.id, []))
                if s is not None
            ]
        return jobs
