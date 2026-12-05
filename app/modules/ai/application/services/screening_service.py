from __future__ import annotations

import logging
import time

from app.common.cqrs.bus import QueryBus
from app.common.utils.ownership import ensure_owner
from app.modules.ai.agents.screening_agent import ScreeningAgent, ScreeningTurn
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository
from app.modules.ai.tools.ai_tool import ToolContext
from app.modules.ai.tools.tool_registries import ScreeningToolRegistry
from app.modules.job.application.queries.get_job_query import GetJobQuery

logger = logging.getLogger("ScreeningService")


class ScreeningService:
    """Candidate screening Q&A, shaped like AiMatchingService: auth/RBAC on the
    route, ownership here, then the agent. The candidate id is bound into the
    ToolContext so get_candidate/get_job can never be pointed at another job or
    candidate than the ones this request was authorized for."""

    def __init__(
        self,
        query_bus: QueryBus,
        cv_analysis_repository: ICvAnalysisRepository,
        screening_agent: ScreeningAgent,
    ) -> None:
        self._queries = query_bus
        self._analyses = cv_analysis_repository
        self._agent = screening_agent

    async def ask_question(
        self,
        recruiter_id: str,
        job_id: str,
        candidate_id: str,
        question: str,
        prior_turns: list[ScreeningTurn] | None = None,
    ) -> str:
        started = time.monotonic()

        job = await self._queries.execute(GetJobQuery(job_id))
        ensure_owner(
            job.posted_by_id,
            recruiter_id,
            "Only the job poster can screen candidates for this job",
            "CANDIDATE_SCREEN_ACCESS_DENIED",
        )

        registry = ScreeningToolRegistry(
            ToolContext(
                query_bus=self._queries,
                cv_analysis_repository=self._analyses,
                recruiter_id=recruiter_id,
                job_id=job_id,
                candidate_id=candidate_id,
                max_candidates=1,
            )
        )
        context = {"jobId": job_id, "recruiterId": recruiter_id, "candidateId": candidate_id}
        logger.info("ai-screening: request received", extra=context)

        answer = await self._agent.ask(registry, question, prior_turns or [])

        logger.info(
            "ai-screening: request completed",
            extra={**context, "durationMs": round((time.monotonic() - started) * 1000)},
        )
        return answer
