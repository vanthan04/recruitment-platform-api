"""Port of the ai service specs (ai-matching, cv-analysis, job-draft, screening,
skill-suggestion) and of analyze-pending-cvs.cron.spec.ts."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, call, create_autospec

import pytest
from langchain_core.messages import AIMessage

from app.common.exceptions.domain_exception import UnauthorizedDomainException
from app.modules.ai.agents.recruitment_agent import RecruitmentAgent
from app.modules.ai.agents.screening_agent import ScreeningAgent, ScreeningTurn
from app.modules.ai.application.jobs.analyze_pending_cvs_cron import AnalyzePendingCvsCron
from app.modules.ai.application.services.ai_matching_service import AiMatchingService
from app.modules.ai.application.services.cv_analysis_service import (
    MAX_EXTRACTED_TEXT_CHARS,
    CvAnalysisService,
)
from app.modules.ai.application.services.job_draft_service import JobDraftService
from app.modules.ai.application.services.screening_service import ScreeningService
from app.modules.ai.application.services.skill_suggestion_service import (
    SkillSuggestionService,
)
from app.modules.ai.domain.entities.cv_analysis import CvAnalysis
from app.modules.ai.domain.exceptions.ai_exceptions import (
    AiProviderException,
    AiTimeoutException,
    InvalidAiOutputException,
)
from app.modules.ai.domain.repositories.cv_analysis_repository import CvFileInfo
from app.modules.ai.domain.value_objects.cv_analysis_status import CvAnalysisStatus
from app.modules.ai.infrastructure.text_extraction.cv_text_extractor import CvTextExtractor
from app.modules.ai.schemas.cv_analysis_extraction_schema import EXTRACT_CV_ANALYSIS_TOOL_NAME
from app.modules.ai.schemas.job_draft_schema import SUBMIT_JOB_DRAFT_TOOL_NAME
from app.modules.ai.schemas.matching_result_schema import CandidateMatch, MatchingResult
from app.modules.ai.schemas.skill_suggestion_schema import SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME
from app.modules.ai.tools.tool_registries import ScreeningToolRegistry
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort
from app.modules.job.application.queries.get_job_query import GetJobQuery
from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from tests.factories import make_settings
from tests.unit.ai.helpers import (
    FakeChatModel,
    make_candidate,
    make_cv_analysis_repository,
    tool_call_message,
)


def make_job(**overrides: Any) -> SimpleNamespace:
    fields: dict[str, Any] = {
        "id": "job-1",
        "title": "Backend Developer",
        "posted_by_id": "recruiter-1",
        "skills": [SimpleNamespace(id="skill-1", name="NestJS", slug="nestjs")],
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


class _RaisingModel:
    def __init__(self, error: Exception) -> None:
        self._error = error

    def bind_tools(self, *_: Any, **__: Any) -> _RaisingModel:
        return self

    async def ainvoke(self, *_: Any, **__: Any) -> AIMessage:
        raise self._error


# ─── AiMatchingService ───────────────────────────────────────


class TestAiMatchingService:
    def setup_method(self) -> None:
        self.query_bus = AsyncMock()
        self.repo = make_cv_analysis_repository()
        self.agent = create_autospec(RecruitmentAgent, instance=True)
        self.service = AiMatchingService(
            self.query_bus, self.repo, self.agent, max_candidates=30, model_name="m"
        )

    async def test_rejects_a_recruiter_who_does_not_own_the_job(self) -> None:
        self.query_bus.execute.return_value = make_job(posted_by_id="someone-else")
        with pytest.raises(UnauthorizedDomainException) as error:
            await self.service.find_matching_candidates("recruiter-1", "job-1")
        assert error.value.code == "JOB_MATCH_ACCESS_DENIED"
        self.repo.search_candidate_pool.assert_not_called()
        self.agent.run.assert_not_called()

    async def test_empty_pool_returns_no_matches_without_invoking_the_agent(self) -> None:
        self.query_bus.execute.return_value = make_job()
        self.repo.search_candidate_pool.return_value = []
        result = await self.service.find_matching_candidates("recruiter-1", "job-1")
        assert result.job_id == "job-1"
        assert result.matches == []
        self.agent.run.assert_not_called()

    async def test_scopes_the_precheck_pool_query_to_this_job(self) -> None:
        self.query_bus.execute.return_value = make_job()
        self.repo.search_candidate_pool.return_value = []
        await self.service.find_matching_candidates("recruiter-1", "job-1")
        (filters,) = self.repo.search_candidate_pool.call_args.args
        assert filters.job_id == "job-1"
        assert filters.skills == ["nestjs"]
        assert filters.limit == 30
        (query,) = self.query_bus.execute.call_args.args
        assert isinstance(query, GetJobQuery)
        assert query.job_id == "job-1"

    async def test_invokes_the_agent_and_maps_its_result_when_the_pool_is_non_empty(
        self,
    ) -> None:
        self.query_bus.execute.return_value = make_job()
        self.repo.search_candidate_pool.return_value = [make_candidate()]
        match = CandidateMatch.model_validate(
            {
                "candidateId": "cand-1",
                "score": 88,
                "matchedSkills": ["NestJS"],
                "missingSkills": [],
                "reason": "Strong backend fit.",
            }
        )
        self.agent.run.return_value = MatchingResult(matches=[match])
        result = await self.service.find_matching_candidates("recruiter-1", "job-1")
        registry, max_candidates = self.agent.run.call_args.args
        assert max_candidates == 30
        assert len(registry.tools) == 5
        assert result.job_id == "job-1"
        assert result.matches == [match]


# ─── CvAnalysisService ───────────────────────────────────────

FILE_INFO = CvFileInfo(
    cv_id="cv-1",
    user_id="user-1",
    file_key="cvs/user-1/2026/09/cv-1.pdf",
    mime_type="application/pdf",
    file_type="PDF",
)

EXTRACTION_ARGS = {
    "summary": "Backend engineer with NestJS experience.",
    "skills": ["NestJS", "PostgreSQL"],
    "experienceYears": 3,
    "education": [],
}


def make_cv_service(model: Any) -> tuple[CvAnalysisService, AsyncMock, AsyncMock, AsyncMock]:
    repo = make_cv_analysis_repository()
    repo.find_by_cv_id.return_value = None
    repo.save.side_effect = lambda analysis: analysis
    repo.find_cv_file_info.return_value = FILE_INFO
    storage = create_autospec(ICvStoragePort, instance=True)
    storage.download_buffer.return_value = b"%PDF-fake"
    extractor = create_autospec(CvTextExtractor, instance=True)
    extractor.extract_text.return_value = "Jane Doe. 3 years experience with NestJS and PostgreSQL."
    service = CvAnalysisService(repo, storage, extractor, model, "gemini-3-pro")
    return service, repo, storage, extractor


class TestCvAnalysisService:
    async def test_persists_a_completed_analysis_on_a_successful_extraction(self) -> None:
        model = FakeChatModel([tool_call_message(EXTRACT_CV_ANALYSIS_TOOL_NAME, EXTRACTION_ARGS)])
        service, repo, storage, extractor = make_cv_service(model)

        await service.analyze_cv("cv-1")

        repo.save.assert_awaited_once()
        saved: CvAnalysis = repo.save.call_args.args[0]
        assert saved.status == CvAnalysisStatus.COMPLETED
        assert saved.skills == ["nestjs", "postgresql"]
        assert saved.experience_years == 3
        assert saved.model == "gemini-3-pro"
        storage.download_buffer.assert_awaited_once_with(FILE_INFO.file_key)
        extractor.extract_text.assert_awaited_once_with(b"%PDF-fake", "PDF")
        _, kwargs = model.bind_calls[0]
        assert kwargs == {"tool_choice": EXTRACT_CV_ANALYSIS_TOOL_NAME}

    async def test_updates_the_existing_analysis_row(self) -> None:
        model = FakeChatModel([tool_call_message(EXTRACT_CV_ANALYSIS_TOOL_NAME, EXTRACTION_ARGS)])
        service, repo, _, _ = make_cv_service(model)
        existing = CvAnalysis(id="analysis-1", cv_id="cv-1", status=CvAnalysisStatus.FAILED)
        repo.find_by_cv_id.return_value = existing
        await service.analyze_cv("cv-1")
        saved = repo.save.call_args.args[0]
        assert saved is existing
        assert saved.status == CvAnalysisStatus.COMPLETED
        assert saved.failure_reason is None

    async def test_truncates_the_extracted_text_it_stores(self) -> None:
        model = FakeChatModel([tool_call_message(EXTRACT_CV_ANALYSIS_TOOL_NAME, EXTRACTION_ARGS)])
        service, repo, _, extractor = make_cv_service(model)
        extractor.extract_text.return_value = "x" * (MAX_EXTRACTED_TEXT_CHARS + 50)
        await service.analyze_cv("cv-1")
        assert len(repo.save.call_args.args[0].extracted_text) == MAX_EXTRACTED_TEXT_CHARS

    async def test_skips_without_saving_when_the_cv_has_no_file_info(self) -> None:
        model = FakeChatModel([AIMessage(content="")])
        service, repo, _, _ = make_cv_service(model)
        repo.find_cv_file_info.return_value = None
        await service.analyze_cv("cv-missing")
        repo.save.assert_not_called()

    async def test_persists_failed_never_raises_when_the_model_skips_the_tool(self) -> None:
        model = FakeChatModel([AIMessage(content="no tool call")])
        service, repo, _, _ = make_cv_service(model)
        assert await service.analyze_cv("cv-1") is None
        repo.save.assert_awaited_once()
        saved = repo.save.call_args.args[0]
        assert saved.status == CvAnalysisStatus.FAILED
        assert "extract_cv_analysis" in saved.failure_reason

    async def test_persists_failed_when_the_extraction_fails_schema_validation(self) -> None:
        model = FakeChatModel(
            [tool_call_message(EXTRACT_CV_ANALYSIS_TOOL_NAME, {"summary": "only this"})]
        )
        service, repo, _, _ = make_cv_service(model)
        await service.analyze_cv("cv-1")
        saved = repo.save.call_args.args[0]
        assert saved.status == CvAnalysisStatus.FAILED
        assert saved.failure_reason.startswith("AI provider returned invalid CV analysis")

    async def test_persists_failed_never_raises_when_text_extraction_fails(self) -> None:
        model = FakeChatModel([AIMessage(content="")])
        service, repo, _, extractor = make_cv_service(model)
        extractor.extract_text.side_effect = ValueError("No extractable text found in CV file")
        assert await service.analyze_cv("cv-1") is None
        repo.save.assert_awaited_once()
        saved = repo.save.call_args.args[0]
        assert saved.status == CvAnalysisStatus.FAILED
        assert "No extractable text" in saved.failure_reason

    async def test_never_raises_even_when_saving_the_failure_fails(self) -> None:
        model = FakeChatModel([AIMessage(content="no tool call")])
        service, repo, _, _ = make_cv_service(model)
        repo.save.side_effect = RuntimeError("db down")
        assert await service.analyze_cv("cv-1") is None


# ─── JobDraftService ─────────────────────────────────────────

VALID_DRAFT = {
    "title": "Senior Backend Developer",
    "description": "We are looking for an experienced backend developer...",
    "requirements": ["3+ years with NestJS", "Strong PostgreSQL skills"],
    "benefits": ["Remote-friendly", "13th month salary"],
}


class TestJobDraftService:
    async def test_returns_the_validated_draft_on_success(self) -> None:
        model = FakeChatModel([tool_call_message(SUBMIT_JOB_DRAFT_TOOL_NAME, VALID_DRAFT)])
        draft = await JobDraftService(model).draft_job(  # type: ignore[arg-type]
            "Senior NestJS dev, HCMC, remote-friendly"
        )
        assert draft.model_dump() == VALID_DRAFT

    async def test_raises_invalid_output_when_the_model_does_not_submit(self) -> None:
        model = FakeChatModel([AIMessage(content="no tool call")])
        with pytest.raises(InvalidAiOutputException):
            await JobDraftService(model).draft_job("some hints")  # type: ignore[arg-type]

    async def test_raises_invalid_output_when_the_submission_fails_validation(self) -> None:
        model = FakeChatModel(
            [tool_call_message(SUBMIT_JOB_DRAFT_TOOL_NAME, {"title": "Missing other fields"})]
        )
        with pytest.raises(InvalidAiOutputException):
            await JobDraftService(model).draft_job("some hints")  # type: ignore[arg-type]

    async def test_translates_a_provider_timeout(self) -> None:
        with pytest.raises(AiTimeoutException):
            await JobDraftService(_RaisingModel(TimeoutError("slow"))).draft_job("hints")  # type: ignore[arg-type]


# ─── ScreeningService ────────────────────────────────────────


def make_screening_service(
    posted_by_id: str = "recruiter-1",
) -> tuple[ScreeningService, AsyncMock]:
    query_bus = AsyncMock()
    query_bus.execute.return_value = make_job(posted_by_id=posted_by_id)
    agent = create_autospec(ScreeningAgent, instance=True)
    agent.ask.return_value = "Yes."
    return ScreeningService(query_bus, make_cv_analysis_repository(), agent), agent


class TestScreeningService:
    async def test_rejects_a_recruiter_who_does_not_own_the_job(self) -> None:
        service, agent = make_screening_service(posted_by_id="someone-else")
        with pytest.raises(UnauthorizedDomainException) as error:
            await service.ask_question(
                "recruiter-1", "job-1", "cand-1", "Does this candidate know NestJS?"
            )
        assert error.value.code == "CANDIDATE_SCREEN_ACCESS_DENIED"
        agent.ask.assert_not_called()

    async def test_invokes_the_agent_with_a_candidate_bound_tool_context(self) -> None:
        service, agent = make_screening_service()
        answer = await service.ask_question(
            "recruiter-1", "job-1", "cand-1", "Does this candidate know NestJS?"
        )
        assert answer == "Yes."
        agent.ask.assert_awaited_once()
        registry, question, prior = agent.ask.call_args.args
        assert isinstance(registry, ScreeningToolRegistry)
        assert question == "Does this candidate know NestJS?"
        assert prior == []
        assert [t.name for t in registry.tools] == ["get_job", "get_candidate", "get_cv_analysis"]

    async def test_passes_prior_turns_through(self) -> None:
        service, agent = make_screening_service()
        turns = [ScreeningTurn(role="user", content="Hi"), ScreeningTurn("assistant", "Hello")]
        await service.ask_question("recruiter-1", "job-1", "cand-1", "And?", turns)
        assert agent.ask.call_args.args[2] == turns


# ─── SkillSuggestionService ──────────────────────────────────

_NOW = datetime(2026, 6, 1, tzinfo=UTC)
TAXONOMY = [
    SkillResponseDto(id=i, name=n, slug=s, created_at=_NOW, updated_at=_NOW)
    for i, n, s in (
        ("skill-1", "NestJS", "nestjs"),
        ("skill-2", "PostgreSQL", "postgresql"),
        ("skill-3", "Docker", "docker"),
    )
]


def make_skill_service(
    model: Any, taxonomy: list[SkillResponseDto] | None = None
) -> SkillSuggestionService:
    query_bus = AsyncMock()
    query_bus.execute.return_value = TAXONOMY if taxonomy is None else taxonomy
    return SkillSuggestionService(query_bus, model)


def suggestion(skill_ids: list[str]) -> FakeChatModel:
    return FakeChatModel(
        [tool_call_message(SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME, {"skillIds": skill_ids})]
    )


class TestSkillSuggestionService:
    async def test_returns_matching_skills_from_the_real_taxonomy(self) -> None:
        service = make_skill_service(suggestion(["skill-1", "skill-2"]))
        result = await service.suggest_skills("Backend Dev", "NestJS + PostgreSQL role")
        assert result == [TAXONOMY[0], TAXONOMY[1]]

    async def test_drops_a_suggested_id_not_in_the_taxonomy(self) -> None:
        service = make_skill_service(suggestion(["skill-1", "fabricated-id"]))
        assert await service.suggest_skills(None, "NestJS role") == [TAXONOMY[0]]

    async def test_empty_taxonomy_returns_nothing_without_calling_the_model(self) -> None:
        model = suggestion([])
        service = make_skill_service(model, [])
        assert await service.suggest_skills(None, "Some role") == []
        assert model.bind_calls == []

    async def test_raises_invalid_output_when_the_model_does_not_submit(self) -> None:
        service = make_skill_service(FakeChatModel([AIMessage(content="no tool call")]))
        with pytest.raises(InvalidAiOutputException):
            await service.suggest_skills(None, "Some role")

    async def test_translates_a_provider_http_error(self) -> None:
        error = Exception("rate limited")
        error.status_code = 429  # type: ignore[attr-defined]
        service = make_skill_service(_RaisingModel(error))
        with pytest.raises(AiProviderException):
            await service.suggest_skills(None, "Some role")


# ─── AnalyzePendingCvsCron ───────────────────────────────────


class TestAnalyzePendingCvsCron:
    def setup_method(self) -> None:
        self.repo = make_cv_analysis_repository()
        self.repo.claim_pending_cv_ids.return_value = []
        self.service = create_autospec(CvAnalysisService, instance=True)

    def cron(self, **settings: Any) -> AnalyzePendingCvsCron:
        return AnalyzePendingCvsCron(self.repo, self.service, make_settings(**settings))

    async def test_converts_the_stale_minutes_to_milliseconds_before_claiming(self) -> None:
        await self.cron(ai_analysis_batch_size=20, ai_analysis_claim_stale_minutes=7).handle()
        self.repo.claim_pending_cv_ids.assert_awaited_once_with(20, 7 * 60_000)

    async def test_analyzes_every_claimed_cv_one_at_a_time(self) -> None:
        self.repo.claim_pending_cv_ids.return_value = ["cv-1", "cv-2"]
        await self.cron().handle()
        assert self.service.analyze_cv.await_args_list == [call("cv-1"), call("cv-2")]

    async def test_does_nothing_when_nothing_is_claimed(self) -> None:
        await self.cron().handle()
        self.service.analyze_cv.assert_not_called()
