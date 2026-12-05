from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.common.cqrs.bus import QueryBus
from app.common.utils.ownership import ensure_owner
from app.modules.ai.agents.recruitment_agent import RecruitmentAgent
from app.modules.ai.domain.entities.cv_analysis import normalize_skills
from app.modules.ai.domain.repositories.cv_analysis_repository import (
    CandidateSearchFilters,
    ICvAnalysisRepository,
)
from app.modules.ai.schemas.matching_result_schema import CandidateMatch
from app.modules.ai.tools.ai_tool import ToolContext
from app.modules.ai.tools.tool_registries import MatchingToolRegistry
from app.modules.job.application.queries.get_job_query import GetJobQuery

logger = logging.getLogger("AiMatchingService")


@dataclass(frozen=True)
class MatchingCandidatesResult:
    job_id: str
    matches: list[CandidateMatch]


class AiMatchingService:
    """Orchestrates "Find matching CVs": route (auth/RBAC) -> here (ownership) -> deterministic
    pool check -> RecruitmentAgent -> validated result. The agent's tools are
    built per request with a ToolContext bound to this request's already
    authorized recruiter/job — the agent never sees the request, the
    recruiter's permissions, or any way to re-authorize itself."""

    def __init__(
        self,
        query_bus: QueryBus,
        cv_analysis_repository: ICvAnalysisRepository,
        recruitment_agent: RecruitmentAgent,
        max_candidates: int,
        model_name: str,
    ) -> None:
        self._queries = query_bus
        self._analyses = cv_analysis_repository
        self._agent = recruitment_agent
        self._max_candidates = max_candidates
        self._model_name = model_name

    async def find_matching_candidates(
        self, recruiter_id: str, job_id: str
    ) -> MatchingCandidatesResult:
        started = time.monotonic()

        # GetJobQuery raises JobNotFoundException for a missing/deleted job.
        job = await self._queries.execute(GetJobQuery(job_id))
        ensure_owner(
            job.posted_by_id,
            recruiter_id,
            "Only the job poster can run candidate matching",
            "JOB_MATCH_ACCESS_DENIED",
        )

        # Deterministic filtering before any AI call — the same query the
        # search_candidates tool runs, done once up front only to decide whether
        # invoking the model is worth it at all (never send it an empty task).
        precheck_pool = await self._analyses.search_candidate_pool(
            CandidateSearchFilters(
                skills=normalize_skills([skill.name for skill in job.skills]),
                limit=self._max_candidates,
                job_id=job_id,
            )
        )
        logger.info(
            "ai-matching: request received",
            extra={
                "jobId": job_id,
                "recruiterId": recruiter_id,
                "candidatePoolSize": len(precheck_pool),
                "model": self._model_name,
            },
        )
        if not precheck_pool:
            return MatchingCandidatesResult(job_id=job_id, matches=[])

        registry = MatchingToolRegistry(
            ToolContext(
                query_bus=self._queries,
                cv_analysis_repository=self._analyses,
                recruiter_id=recruiter_id,
                job_id=job_id,
                max_candidates=self._max_candidates,
            )
        )
        result = await self._agent.run(registry, self._max_candidates)

        logger.info(
            "ai-matching: request completed",
            extra={
                "jobId": job_id,
                "recruiterId": recruiter_id,
                "matchCount": len(result.matches),
                "durationMs": round((time.monotonic() - started) * 1000),
            },
        )
        return MatchingCandidatesResult(job_id=job_id, matches=result.matches)
