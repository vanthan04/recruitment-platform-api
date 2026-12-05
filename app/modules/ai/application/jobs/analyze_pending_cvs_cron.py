from __future__ import annotations

import logging

from app.common.config.settings import Settings
from app.modules.ai.application.services.cv_analysis_service import CvAnalysisService
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository

logger = logging.getLogger("AnalyzePendingCvsCron")

# @Cron(CronExpression.EVERY_10_MINUTES).
ANALYZE_PENDING_CVS_TRIGGER = {"minute": "*/10"}


class AnalyzePendingCvsCron:
    """Safety net for the ``cv.uploaded`` listener: picks up CVs left
    PENDING/FAILED by a listener failure or a restart mid-analysis, and backfills
    CVs uploaded before AI analysis existed. The batch is bounded
    (AI_ANALYSIS_BATCH_SIZE) so a backlog cannot spike provider cost in one run.

    ``claim_pending_cv_ids`` (not a plain read) marks each CV before it is
    analyzed, so the next tick does not re-claim — and pay for twice — a CV this
    run still has in flight (see AI_ANALYSIS_CLAIM_STALE_MINUTES).
    """

    def __init__(
        self,
        cv_analysis_repository: ICvAnalysisRepository,
        cv_analysis_service: CvAnalysisService,
        settings: Settings,
    ) -> None:
        self._analyses = cv_analysis_repository
        self._service = cv_analysis_service
        self._settings = settings

    async def handle(self) -> None:
        cv_ids = await self._analyses.claim_pending_cv_ids(
            self._settings.ai_analysis_batch_size,
            self._settings.ai_analysis_claim_stale_minutes * 60_000,
        )
        if not cv_ids:
            return
        logger.info("AnalyzePendingCvsCron: analyzing %s pending CV(s)", len(cv_ids))
        for cv_id in cv_ids:
            # analyze_cv never raises: one CV's failure must not stop the batch.
            await self._service.analyze_cv(cv_id)
