from __future__ import annotations

import asyncio

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.ai.application.dto.ai_response_dtos import (
    JobRecommendationsDto,
    RecommendedJobCompanyDto,
    RecommendedJobDto,
    RecommendedJobSummaryDto,
)
from app.modules.ai.domain.repositories.job_recommendation_repository import (
    RECOMMENDATION_CANDIDATE_POOL,
    IJobRecommendationRepository,
    RecommendableJobRecord,
)
from app.modules.ai.domain.services.skill_match import rank_jobs_by_skill_match

MAX_RECOMMENDATIONS = 20


def _to_summary(job: RecommendableJobRecord) -> RecommendedJobSummaryDto:
    return RecommendedJobSummaryDto(
        id=job.id,
        title=job.title,
        location=job.location,
        employment_type=job.employment_type,
        work_mode=job.work_mode,
        level=job.level,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        currency=job.currency,
        expires_at=job.expires_at,
        created_at=job.created_at,
        company=RecommendedJobCompanyDto(
            id=job.company.id, name=job.company.name, logo_url=job.company.logo_url
        ),
    )


class GetJobRecommendationsQuery(Query[JobRecommendationsDto]):
    def __init__(self, user_id: str, limit: int = 10) -> None:
        self.user_id = user_id
        self.limit = limit


@query_handler(GetJobRecommendationsQuery)
class GetJobRecommendationsHandler(
    IQueryHandler[GetJobRecommendationsQuery, JobRecommendationsDto]
):
    """Jobs a candidate is likely a fit for, from the skills the AI extracted
    from their CVs. No model call here — see ``skill_match``."""

    def __init__(self, recommendation_repository: IJobRecommendationRepository) -> None:
        self._repository = recommendation_repository

    async def execute(self, query: GetJobRecommendationsQuery) -> JobRecommendationsDto:
        profile = await self._repository.find_candidate_skill_profile(query.user_id)

        # Nothing to match on yet: don't even load jobs.
        if not profile.skills:
            return JobRecommendationsDto(
                has_analyzed_cv=profile.has_analyzed_cv, candidate_skills=[], items=[]
            )

        jobs, display_names = await asyncio.gather(
            self._repository.find_open_jobs_not_applied_by(
                query.user_id, RECOMMENDATION_CANDIDATE_POOL
            ),
            # CV analysis stores skills normalized ("mysql") for matching; show them
            # the way the catalogue (and every job card) spells them.
            self._repository.find_skill_display_names(profile.skills),
        )
        ranked = rank_jobs_by_skill_match(
            jobs, profile.skills, min(max(query.limit, 1), MAX_RECOMMENDATIONS)
        )

        return JobRecommendationsDto(
            has_analyzed_cv=profile.has_analyzed_cv,
            candidate_skills=[display_names.get(skill, skill) for skill in profile.skills],
            items=[
                RecommendedJobDto(
                    job=_to_summary(entry.job),
                    matched_skills=entry.matched_skills,
                    missing_skills=entry.missing_skills,
                    match_score=_round2(entry.score),
                )
                for entry in ranked
            ],
        )


def _round2(value: float) -> float:
    # `Math.round(score * 100) / 100`: half rounds up, not to even.
    return int(value * 100 + 0.5) / 100
