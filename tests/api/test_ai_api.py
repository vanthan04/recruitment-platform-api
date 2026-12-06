"""HTTP contract of the ai routes: /jobs/{id}/matching-candidates,
/jobs/{id}/candidates/{id}/screening-questions, /jobs/skill-suggestions,
/jobs/draft and /job-recommendations.

The real services and agents run; only the repositories and the chat models
are fakes."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.common.cqrs.bus import QueryBus
from app.common.enums.permission import Permission
from app.common.enums.user_role import UserRole
from app.modules.ai.agents.recruitment_agent import RecruitmentAgent
from app.modules.ai.agents.screening_agent import ScreeningAgent
from app.modules.ai.application.services.ai_matching_service import AiMatchingService
from app.modules.ai.application.services.job_draft_service import JobDraftService
from app.modules.ai.application.services.screening_service import ScreeningService
from app.modules.ai.application.services.skill_suggestion_service import (
    SkillSuggestionService,
)
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository
from app.modules.ai.domain.repositories.job_recommendation_repository import (
    CandidateSkillProfile,
    IJobRecommendationRepository,
    RecommendableJobRecord,
    RecommendedJobCompany,
)
from app.modules.ai.schemas.job_draft_schema import SUBMIT_JOB_DRAFT_TOOL_NAME
from app.modules.ai.schemas.matching_result_schema import SUBMIT_MATCHING_RESULT_TOOL_NAME
from app.modules.ai.schemas.skill_suggestion_schema import SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME
from app.modules.skill.domain.entities.skill import Skill
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository
from tests.api.test_api_contract import make_job
from tests.unit.ai.helpers import FakeChatModel, make_candidate, text, tool_call

from .conftest import GRANTS, Mocks, bearer

JOB_ID = "11111111-1111-4111-8111-111111111111"
JOBS = "/api/v1/jobs"
MATCHING = f"{JOBS}/{JOB_ID}/matching-candidates"
SCREENING = f"{JOBS}/{JOB_ID}/candidates/cand-1/screening-questions"
SUGGESTIONS = f"{JOBS}/skill-suggestions"
DRAFT = f"{JOBS}/draft"
RECOMMENDATIONS = "/api/v1/job-recommendations"
CREATED = datetime(2026, 6, 1, tzinfo=UTC)

VALID_MATCH = {
    "candidateId": "cand-1",
    "score": 88,
    "matchedSkills": ["NestJS"],
    "missingSkills": [],
    "reason": "Strong backend fit.",
}
VALID_DRAFT = {
    "title": "Senior Backend Developer",
    "description": "We are looking for an experienced backend developer...",
    "requirements": ["3+ years with NestJS"],
    "benefits": ["Remote-friendly"],
}


@pytest.fixture(autouse=True)
def ai_grants() -> Iterator[None]:
    saved = dict(GRANTS)
    GRANTS[UserRole.RECRUITER] = frozenset(
        p.value
        for p in (
            Permission.JOB_MATCH_CANDIDATES,
            Permission.CANDIDATE_SCREEN,
            Permission.JOB_CREATE,
        )
    )
    GRANTS[UserRole.CANDIDATE] = frozenset({Permission.APPLICATION_CREATE.value})
    yield
    GRANTS.clear()
    GRANTS.update(saved)


@dataclass
class Ai:
    client: TestClient
    mocks: Mocks
    analyses: AsyncMock
    recommendations: AsyncMock
    skills: AsyncMock

    def models(self, *responses: Any) -> FakeChatModel:
        """Wires the real services to one fake chat model replaying ``responses``."""
        model = FakeChatModel(list(responses))
        container = self.client.app.state.container  # type: ignore[attr-defined]
        query_bus = container.resolve(QueryBus)
        container.override(
            AiMatchingService,
            AiMatchingService(
                query_bus,
                self.analyses,
                RecruitmentAgent(model),
                30,
                "test-model",  # type: ignore[arg-type]
            ),
        )
        container.override(
            ScreeningService,
            ScreeningService(query_bus, self.analyses, ScreeningAgent(model)),  # type: ignore[arg-type]
        )
        container.override(SkillSuggestionService, SkillSuggestionService(query_bus, model))  # type: ignore[arg-type]
        container.override(JobDraftService, JobDraftService(model))  # type: ignore[arg-type]
        return model


@pytest.fixture
def ai(client: TestClient, mocks: Mocks) -> Ai:
    analyses = create_autospec(ICvAnalysisRepository, instance=True)
    recommendations = create_autospec(IJobRecommendationRepository, instance=True)
    skills = create_autospec(ISkillRepository, instance=True)
    container = client.app.state.container  # type: ignore[attr-defined]
    container.override(ICvAnalysisRepository, analyses)
    container.override(IJobRecommendationRepository, recommendations)
    container.override(ISkillRepository, skills)
    mocks.jobs.find_by_id.return_value = make_job()
    return Ai(client, mocks, analyses, recommendations, skills)


def recruiter() -> dict[str, str]:
    return bearer("recruiter-1", UserRole.RECRUITER)


def candidate() -> dict[str, str]:
    return bearer("cand-1", UserRole.CANDIDATE)


def assert_validation(response: Any, *messages: str) -> None:
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == ", ".join(messages)


def assert_masked_503(response: Any) -> None:
    """An AI failure is a 503 whose body, like every 5xx, never echoes the
    real message or code (those are logged server-side only)."""
    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert (body["message"], body["code"]) == ("Internal server error", "INTERNAL_SERVER_ERROR")


# ─── POST /jobs/:id/matching-candidates ──────────────────────


class TestMatchingCandidates:
    def test_returns_the_agents_validated_matches(self, ai: Ai) -> None:
        ai.analyses.search_candidate_pool.return_value = [make_candidate()]
        ai.models(
            tool_call("search_candidates"),
            tool_call(SUBMIT_MATCHING_RESULT_TOOL_NAME, {"matches": [VALID_MATCH]}),
        )
        response = ai.client.post(MATCHING, headers=recruiter())
        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["message"] == "Matching candidates retrieved successfully"
        assert body["data"] == {"jobId": JOB_ID, "matches": [VALID_MATCH]}

    def test_an_empty_applicant_pool_never_calls_the_model(self, ai: Ai) -> None:
        ai.analyses.search_candidate_pool.return_value = []
        model = ai.models(text("unused"))
        response = ai.client.post(MATCHING, headers=recruiter())
        assert response.status_code == 201
        assert response.json()["data"] == {"jobId": JOB_ID, "matches": []}
        assert model.bound.calls == []

    def test_another_recruiters_job_is_403(self, ai: Ai) -> None:
        ai.mocks.jobs.find_by_id.return_value = make_job(posted_by_id="someone-else")
        ai.models(text("unused"))
        response = ai.client.post(MATCHING, headers=recruiter())
        assert response.status_code == 403
        assert response.json()["code"] == "JOB_MATCH_ACCESS_DENIED"
        ai.analyses.search_candidate_pool.assert_not_called()

    def test_a_missing_job_is_404(self, ai: Ai) -> None:
        ai.mocks.jobs.find_by_id.return_value = None
        ai.models(text("unused"))
        response = ai.client.post(MATCHING, headers=recruiter())
        assert response.status_code == 404
        assert response.json()["code"] == "JOB_NOT_FOUND"

    def test_an_invalid_model_result_is_503(self, ai: Ai) -> None:
        ai.analyses.search_candidate_pool.return_value = [make_candidate()]
        ai.models(text("I'd rather not."))
        response = ai.client.post(MATCHING, headers=recruiter())
        assert_masked_503(response)

    def test_an_unconfigured_provider_is_503_not_a_crash(self, ai: Ai) -> None:
        # The app's own chat model: no API key in the test settings.
        ai.analyses.search_candidate_pool.return_value = [make_candidate()]
        response = ai.client.post(MATCHING, headers=recruiter())
        assert_masked_503(response)

    def test_needs_the_match_permission(self, ai: Ai) -> None:
        assert ai.client.post(MATCHING, headers=candidate()).status_code == 403

    def test_needs_authentication(self, ai: Ai) -> None:
        assert ai.client.post(MATCHING).status_code == 401


# ─── POST /jobs/:id/candidates/:id/screening-questions ───────


class TestScreeningQuestions:
    def test_answers_the_question(self, ai: Ai) -> None:
        ai.analyses.find_candidate_by_user_id.return_value = make_candidate()
        model = ai.models(tool_call("get_candidate", {"candidateId": "x"}), text(" Yes. "))
        response = ai.client.post(
            SCREENING,
            json={
                "question": "Does this candidate know NestJS?",
                "priorMessages": [
                    {"role": "user", "content": "Hi"},
                    {"role": "assistant", "content": "Hello"},
                ],
            },
            headers=recruiter(),
        )
        assert response.status_code == 201
        body = response.json()
        assert body["message"] == "Screening answer generated successfully"
        assert body["data"] == {"jobId": JOB_ID, "candidateId": "cand-1", "answer": "Yes."}
        # The tool looked up the path's candidate, not the model's argument.
        ai.analyses.find_candidate_by_user_id.assert_awaited_once_with("cand-1", JOB_ID)
        assert [m.content for m in model.bound.calls[0][1:]] == [
            "Hi",
            "Hello",
            "Does this candidate know NestJS?",
        ]

    def test_another_recruiters_job_is_403(self, ai: Ai) -> None:
        ai.mocks.jobs.find_by_id.return_value = make_job(posted_by_id="someone-else")
        ai.models(text("unused"))
        response = ai.client.post(SCREENING, json={"question": "Q?"}, headers=recruiter())
        assert response.status_code == 403
        assert response.json()["code"] == "CANDIDATE_SCREEN_ACCESS_DENIED"

    def test_validation_messages_in_nest_order(self, ai: Ai) -> None:
        response = ai.client.post(
            SCREENING,
            json={
                "question": "",
                "priorMessages": [{"role": "system", "content": 5}, "nope"],
            },
            headers=recruiter(),
        )
        assert_validation(
            response,
            "question should not be empty",
            "priorMessages.0.role must be one of the following values: user, assistant",
            "priorMessages.0.content must be shorter than or equal to 4000 characters",
            "priorMessages.0.content must be a string",
            "priorMessages.1.nested property priorMessages must be either object or array",
        )

    def test_missing_question_and_too_many_prior_messages(self, ai: Ai) -> None:
        turns = [{"role": "user", "content": "x"}] * 21
        response = ai.client.post(SCREENING, json={"priorMessages": turns}, headers=recruiter())
        assert_validation(
            response,
            "question must be shorter than or equal to 1000 characters",
            "question should not be empty",
            "question must be a string",
            "priorMessages must contain no more than 20 elements",
        )

    def test_a_too_long_question(self, ai: Ai) -> None:
        response = ai.client.post(SCREENING, json={"question": "x" * 1001}, headers=recruiter())
        assert_validation(response, "question must be shorter than or equal to 1000 characters")

    def test_prior_messages_must_be_an_array(self, ai: Ai) -> None:
        response = ai.client.post(
            SCREENING, json={"question": "Q?", "priorMessages": "x"}, headers=recruiter()
        )
        assert_validation(
            response,
            "priorMessages must contain no more than 20 elements",
            "priorMessages must be an array",
        )

    def test_rejects_unknown_properties(self, ai: Ai) -> None:
        response = ai.client.post(
            SCREENING, json={"question": "Q?", "jobId": "other"}, headers=recruiter()
        )
        assert_validation(response, "property jobId should not exist")

    def test_needs_the_screen_permission(self, ai: Ai) -> None:
        response = ai.client.post(SCREENING, json={"question": "Q?"}, headers=candidate())
        assert response.status_code == 403


# ─── POST /jobs/skill-suggestions ────────────────────────────


def skill(skill_id: str, name: str) -> Skill:
    return Skill(id=skill_id, name=name, slug=name.lower(), created_at=CREATED, updated_at=CREATED)


class TestSkillSuggestions:
    def test_returns_only_skills_from_the_taxonomy(self, ai: Ai) -> None:
        ai.skills.find_all.return_value = [skill("skill-1", "NestJS"), skill("skill-2", "Go")]
        ai.models(tool_call(SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME, {"skillIds": ["skill-1", "fake"]}))
        response = ai.client.post(
            SUGGESTIONS,
            json={"title": "Backend Dev", "description": "NestJS role"},
            headers=recruiter(),
        )
        assert response.status_code == 201
        body = response.json()
        assert body["message"] == "Skill suggestions generated successfully"
        [suggested] = body["data"]["suggestedSkills"]
        assert (suggested["id"], suggested["name"], suggested["slug"]) == (
            "skill-1",
            "NestJS",
            "nestjs",
        )

    def test_validation_messages(self, ai: Ai) -> None:
        response = ai.client.post(
            SUGGESTIONS, json={"title": "x" * 151, "description": 1}, headers=recruiter()
        )
        assert_validation(
            response,
            "title must be shorter than or equal to 150 characters",
            "description must be shorter than or equal to 5000 characters",
            "description must be a string",
        )

    def test_needs_the_job_create_permission(self, ai: Ai) -> None:
        response = ai.client.post(SUGGESTIONS, json={"description": "d"}, headers=candidate())
        assert response.status_code == 403


# ─── POST /jobs/draft ────────────────────────────────────────


class TestDraft:
    def test_returns_the_draft(self, ai: Ai) -> None:
        ai.models(tool_call(SUBMIT_JOB_DRAFT_TOOL_NAME, VALID_DRAFT))
        response = ai.client.post(DRAFT, json={"hints": "Senior NestJS dev"}, headers=recruiter())
        assert response.status_code == 201
        body = response.json()
        assert body["message"] == "Job draft generated successfully"
        assert body["data"] == VALID_DRAFT
        ai.mocks.jobs.save.assert_not_called()

    def test_an_invalid_draft_is_503(self, ai: Ai) -> None:
        ai.models(tool_call(SUBMIT_JOB_DRAFT_TOOL_NAME, {"title": "only"}))
        response = ai.client.post(DRAFT, json={"hints": "h"}, headers=recruiter())
        assert_masked_503(response)

    def test_validation_messages(self, ai: Ai) -> None:
        assert_validation(
            ai.client.post(DRAFT, json={}, headers=recruiter()),
            "hints must be shorter than or equal to 2000 characters",
            "hints should not be empty",
            "hints must be a string",
        )

    def test_does_not_hit_the_job_by_id_route(self, ai: Ai) -> None:
        # /jobs/draft is a POST of its own, not POST /jobs/{id}/...
        ai.models(text("unused"))
        assert ai.client.post(DRAFT, json={"hints": "h"}, headers=candidate()).status_code == 403


# ─── GET /job-recommendations ────────────────────────────────


def record(job_id: str, skill_names: list[str]) -> RecommendableJobRecord:
    return RecommendableJobRecord(
        id=job_id,
        title=f"Job {job_id}",
        location="Hà Nội",
        employment_type="FULL_TIME",
        work_mode="HYBRID",
        level=None,
        salary_min=None,
        salary_max=None,
        currency="VND",
        expires_at=None,
        created_at=CREATED,
        company=RecommendedJobCompany(id="c1", name="Acme", logo_url=None),
        skill_names=skill_names,
    )


class TestJobRecommendations:
    def test_returns_ranked_recommendations(self, ai: Ai) -> None:
        ai.recommendations.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=True, skills=["nestjs", "docker"]
        )
        ai.recommendations.find_open_jobs_not_applied_by.return_value = [
            record("a", ["NestJS", "Go", "Rust"]),
            record("b", ["NestJS", "Docker"]),
        ]
        ai.recommendations.find_skill_display_names.return_value = {"nestjs": "NestJS"}
        response = ai.client.get(f"{RECOMMENDATIONS}?limit=5", headers=candidate())
        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "Job recommendations retrieved successfully"
        data = body["data"]
        assert data["hasAnalyzedCv"] is True
        assert data["candidateSkills"] == ["NestJS", "docker"]
        assert [i["job"]["id"] for i in data["items"]] == ["b", "a"]
        assert data["items"][1] == {
            "job": {
                "id": "a",
                "title": "Job a",
                "location": "Hà Nội",
                "employmentType": "FULL_TIME",
                "workMode": "HYBRID",
                "level": None,
                "salaryMin": None,
                "salaryMax": None,
                "currency": "VND",
                "expiresAt": None,
                "createdAt": "2026-06-01T00:00:00.000Z",
                "company": {"id": "c1", "name": "Acme", "logoUrl": None},
            },
            "matchedSkills": ["NestJS"],
            "missingSkills": ["Go", "Rust"],
            "matchScore": 0.33,
        }
        ai.recommendations.find_candidate_skill_profile.assert_awaited_once_with("cand-1")

    @pytest.mark.parametrize("limit", ["0", "21", "abc"])
    def test_validates_the_limit(self, ai: Ai, limit: str) -> None:
        response = ai.client.get(f"{RECOMMENDATIONS}?limit={limit}", headers=candidate())
        assert response.status_code == 400
        assert response.json()["code"] == "VALIDATION_ERROR"

    def test_is_for_candidates_only(self, ai: Ai) -> None:
        assert ai.client.get(RECOMMENDATIONS, headers=recruiter()).status_code == 403

    def test_needs_authentication(self, ai: Ai) -> None:
        assert ai.client.get(RECOMMENDATIONS).status_code == 401
