from __future__ import annotations

from collections import defaultdict

from sqlalchemy import exists, func, select

from app.common.database.database import Database
from app.common.database.models import (
    CompanyModel,
    CvAnalysisModel,
    CvModel,
    JobApplicationModel,
    JobModel,
    JobSkillModel,
    SkillModel,
)
from app.common.database.models.cv import CvAnalysisStatusColumn, CvStatusColumn
from app.common.database.models.job import JobStatusColumn
from app.common.utils.time import utcnow
from app.modules.ai.domain.entities.cv_analysis import normalize_skills
from app.modules.ai.domain.repositories.job_recommendation_repository import (
    CandidateSkillProfile,
    IJobRecommendationRepository,
    RecommendableJobRecord,
    RecommendedJobCompany,
)


def _value(enum_or_none: object) -> str | None:
    return None if enum_or_none is None else str(getattr(enum_or_none, "value", enum_or_none))


class JobRecommendationSqlAlchemyRepository(IJobRecommendationRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_candidate_skill_profile(self, user_id: str) -> CandidateSkillProfile:
        # Skills of the candidate's published, not deleted CVs whose analysis completed.
        stmt = (
            select(CvAnalysisModel.skills)
            .join(CvModel, CvModel.id == CvAnalysisModel.cv_id)
            .where(
                CvAnalysisModel.status == CvAnalysisStatusColumn.COMPLETED,
                CvModel.user_id == user_id,
                CvModel.deleted_at.is_(None),
                CvModel.status == CvStatusColumn.PUBLISHED,
            )
        )
        async with self._db.session() as s:
            analyses = (await s.scalars(stmt)).all()
        return CandidateSkillProfile(
            has_analyzed_cv=len(analyses) > 0,
            skills=normalize_skills([skill for skills in analyses for skill in skills or []]),
        )

    async def find_open_jobs_not_applied_by(
        self, user_id: str, limit: int
    ) -> list[RecommendableJobRecord]:
        stmt = (
            select(JobModel, CompanyModel)
            .join(CompanyModel, CompanyModel.id == JobModel.company_id)
            .where(
                # The public job search's "can still be applied to" rule: an expired
                # job is only closed by the hourly cron, so the date is checked too.
                JobModel.status == JobStatusColumn.OPEN,
                JobModel.deleted_at.is_(None),
                JobModel.expires_at.is_(None) | (JobModel.expires_at > utcnow()),
                exists().where(JobSkillModel.job_id == JobModel.id),
                ~exists().where(
                    JobApplicationModel.job_id == JobModel.id,
                    JobApplicationModel.user_id == user_id,
                ),
            )
            .order_by(JobModel.created_at.desc())
            .limit(limit)
        )
        async with self._db.session() as s:
            rows = (await s.execute(stmt)).all()
            job_ids = [job.id for job, _ in rows]
            skill_names: dict[str, list[str]] = defaultdict(list)
            if job_ids:
                skill_rows = await s.execute(
                    select(JobSkillModel.job_id, SkillModel.name)
                    .join(SkillModel, SkillModel.id == JobSkillModel.skill_id)
                    .where(JobSkillModel.job_id.in_(job_ids))
                )
                for job_id, name in skill_rows.all():
                    skill_names[job_id].append(name)

        return [
            RecommendableJobRecord(
                id=job.id,
                title=job.title,
                location=job.location,
                employment_type=str(_value(job.employment_type)),
                work_mode=str(_value(job.work_mode)),
                level=_value(job.level),
                salary_min=job.salary_min,
                salary_max=job.salary_max,
                currency=job.currency,
                expires_at=job.expires_at,
                created_at=job.created_at,
                company=RecommendedJobCompany(
                    id=company.id, name=company.name, logo_url=company.logo_url
                ),
                skill_names=skill_names[job.id],
            )
            for job, company in rows
        ]

    async def find_skill_display_names(self, normalized_skills: list[str]) -> dict[str, str]:
        if not normalized_skills:
            return {}
        # Catalogue skills whose name equals one of these, ignoring case; oldest
        # first, a stable pick when two entries differ only in case.
        stmt = (
            select(SkillModel.name)
            .where(func.lower(SkillModel.name).in_([s.lower() for s in normalized_skills]))
            .order_by(SkillModel.created_at.asc())
        )
        async with self._db.session() as s:
            names = (await s.scalars(stmt)).all()
        display: dict[str, str] = {}
        for name in names:
            display.setdefault(name.strip().lower(), name.strip())
        return display
