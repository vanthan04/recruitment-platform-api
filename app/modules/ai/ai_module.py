"""AI-driven features. Five capabilities, each with its own independently
configurable chat model (see ``infrastructure/providers/chat_model_provider``):
candidate matching (RecruitmentAgent), CV analysis (CvAnalysisService),
candidate screening Q&A (ScreeningAgent), job skill suggestion
(SkillSuggestionService) and job description drafting (JobDraftService). Only
matching and screening are LangGraph agents (they decide which of several tools
to call); the others are single forced-tool completions. Job recommendations
need no model call at all: they match the skills CV analysis already extracted.

Reads other modules only one way: job/application/skill queries over the shared
QueryBus, the cv module's storage port to download a CV, and (for the candidate
read model) the users/cvs tables directly. No module depends on this one.
"""

from __future__ import annotations

from app.common.config.settings import Settings
from app.common.cqrs.bus import QueryBus
from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.module import CronJob, Module
from app.modules.ai.agents.recruitment_agent import RecruitmentAgent
from app.modules.ai.agents.screening_agent import ScreeningAgent
from app.modules.ai.application.jobs.analyze_pending_cvs_cron import (
    ANALYZE_PENDING_CVS_TRIGGER,
    AnalyzePendingCvsCron,
)
from app.modules.ai.application.queries.get_job_recommendations_query import (
    GetJobRecommendationsHandler,
)
from app.modules.ai.application.services.ai_matching_service import AiMatchingService
from app.modules.ai.application.services.cv_analysis_service import CvAnalysisService
from app.modules.ai.application.services.job_draft_service import JobDraftService
from app.modules.ai.application.services.screening_service import ScreeningService
from app.modules.ai.application.services.skill_suggestion_service import SkillSuggestionService
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository
from app.modules.ai.domain.repositories.job_recommendation_repository import (
    IJobRecommendationRepository,
)
from app.modules.ai.infrastructure.listeners.cv_events_listener import CvEventsListener
from app.modules.ai.infrastructure.persistence.sqlalchemy.cv_analysis_sqlalchemy_repository import (  # noqa: E501
    CvAnalysisSqlAlchemyRepository,
)
from app.modules.ai.infrastructure.persistence.sqlalchemy.job_recommendation_sqlalchemy_repository import (  # noqa: E501
    JobRecommendationSqlAlchemyRepository,
)
from app.modules.ai.infrastructure.providers.chat_model_provider import (
    CV_ANALYSIS_CHAT_MODEL,
    JOB_DRAFT_CHAT_MODEL,
    MATCHING_CHAT_MODEL,
    SCREENING_CHAT_MODEL,
    SKILL_SUGGESTION_CHAT_MODEL,
    chat_model_factory,
    resolve_model_name,
)
from app.modules.ai.infrastructure.text_extraction.cv_text_extractor import CvTextExtractor
from app.modules.ai.presentation.controllers.ai_controller import ai_controller
from app.modules.ai.presentation.controllers.job_recommendation_controller import (
    job_recommendation_controller,
)
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort


def _providers(container: Container) -> None:
    container.bind(ICvAnalysisRepository, CvAnalysisSqlAlchemyRepository)
    container.bind(IJobRecommendationRepository, JobRecommendationSqlAlchemyRepository)
    container.bind(CvTextExtractor)

    container.bind_factory(MATCHING_CHAT_MODEL, chat_model_factory("MATCHING"))
    container.bind_factory(CV_ANALYSIS_CHAT_MODEL, chat_model_factory("CV_ANALYSIS"))
    container.bind_factory(SCREENING_CHAT_MODEL, chat_model_factory("SCREENING"))
    container.bind_factory(SKILL_SUGGESTION_CHAT_MODEL, chat_model_factory("SKILL_SUGGESTION"))
    container.bind_factory(JOB_DRAFT_CHAT_MODEL, chat_model_factory("JOB_DRAFT"))

    container.bind_factory(
        CvAnalysisService,
        lambda c: CvAnalysisService(
            c.resolve(ICvAnalysisRepository),
            c.resolve(ICvStoragePort),
            c.resolve(CvTextExtractor),
            c.resolve(CV_ANALYSIS_CHAT_MODEL),
            resolve_model_name(c.resolve(Settings), "CV_ANALYSIS"),
        ),
    )
    container.bind_factory(
        RecruitmentAgent, lambda c: RecruitmentAgent(c.resolve(MATCHING_CHAT_MODEL))
    )
    container.bind_factory(
        AiMatchingService,
        lambda c: AiMatchingService(
            c.resolve(QueryBus),
            c.resolve(ICvAnalysisRepository),
            c.resolve(RecruitmentAgent),
            c.resolve(Settings).ai_max_candidates,
            resolve_model_name(c.resolve(Settings), "MATCHING"),
        ),
    )
    container.bind_factory(
        ScreeningAgent, lambda c: ScreeningAgent(c.resolve(SCREENING_CHAT_MODEL))
    )
    container.bind(ScreeningService)
    container.bind_factory(
        SkillSuggestionService,
        lambda c: SkillSuggestionService(
            c.resolve(QueryBus), c.resolve(SKILL_SUGGESTION_CHAT_MODEL)
        ),
    )
    container.bind_factory(
        JobDraftService, lambda c: JobDraftService(c.resolve(JOB_DRAFT_CHAT_MODEL))
    )
    container.bind(CvEventsListener)
    container.bind(AnalyzePendingCvsCron)


def _on_startup(container: Container) -> None:
    # @OnEvent(CV_UPLOADED_EVENT) registration.
    container.resolve(CvEventsListener).register(container.resolve(EventBus))


ai_module = Module(
    name="ai",
    providers=_providers,
    query_handlers=[GetJobRecommendationsHandler],
    controllers=[ai_controller, job_recommendation_controller],
    cron_jobs=[CronJob("analyze-pending-cvs", AnalyzePendingCvsCron, ANALYZE_PENDING_CVS_TRIGGER)],
    on_startup=_on_startup,
)
