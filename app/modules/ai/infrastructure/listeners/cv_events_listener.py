from __future__ import annotations

import logging

from app.common.events.event_bus import EventBus
from app.modules.ai.application.services.cv_analysis_service import CvAnalysisService
from app.modules.cv.infrastructure.events.cv_uploaded_event import (
    CV_UPLOADED_EVENT,
    CvUploadedEvent,
)

logger = logging.getLogger("CvEventsListener")


class CvEventsListener:
    """Analyzes a CV once it is uploaded. Fire-and-forget from the cv module's
    point of view: a failure never reaches the (already answered) upload
    request. The analyze-pending-cvs cron is the safety net when this listener
    fails before the service's own error handling runs, or the process restarts
    mid-analysis."""

    def __init__(self, cv_analysis_service: CvAnalysisService) -> None:
        self._service = cv_analysis_service

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(CV_UPLOADED_EVENT, self.handle_cv_uploaded)

    async def handle_cv_uploaded(self, event: CvUploadedEvent) -> None:
        try:
            await self._service.analyze_cv(event.cv_id)
        except Exception:
            logger.exception("Failed to handle %s for cv %s", CV_UPLOADED_EVENT, event.cv_id)
