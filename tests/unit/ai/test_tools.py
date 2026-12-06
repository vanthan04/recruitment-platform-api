"""Port of the tool specs (get-applications, get-candidate, get-cv-analysis,
get-job, search-candidates) plus the submission tools' schemas."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from app.modules.ai.domain.entities.cv_analysis import CvAnalysis
from app.modules.ai.domain.value_objects.cv_analysis_status import CvAnalysisStatus
from app.modules.ai.schemas.cv_analysis_extraction_schema import (
    CvAnalysisExtraction,
    extract_cv_analysis_tool,
)
from app.modules.ai.schemas.matching_result_schema import (
    MatchingResult,
    submit_matching_result_tool,
)
from app.modules.ai.schemas.skill_suggestion_schema import submit_skill_suggestions_tool
from app.modules.ai.tools.ai_tool import ToolContext
from app.modules.ai.tools.get_applications_tool import create_get_applications_tool
from app.modules.ai.tools.get_candidate_tool import create_get_candidate_tool
from app.modules.ai.tools.get_cv_analysis_tool import create_get_cv_analysis_tool
from app.modules.ai.tools.get_job_tool import create_get_job_tool
from app.modules.ai.tools.search_candidates_tool import create_search_candidates_tool
from app.modules.application.application.queries.list_applications_by_job_query import (
    ListApplicationsByJobQuery,
)
from app.modules.job.application.queries.get_job_query import GetJobQuery
from tests.unit.ai.helpers import make_candidate, make_cv_analysis_repository


def make_ctx(**overrides: Any) -> ToolContext:
    fields: dict[str, Any] = {
        "query_bus": AsyncMock(),
        "cv_analysis_repository": make_cv_analysis_repository(),
        "recruiter_id": "recruiter-1",
        "job_id": "job-1",
        "max_candidates": 30,
    }
    fields.update(overrides)
    return ToolContext(**fields)


def query_of(ctx: ToolContext) -> Any:
    (query,) = ctx.query_bus.execute.call_args.args  # type: ignore[attr-defined]
    return query


class TestGetApplicationsTool:
    @staticmethod
    def ctx() -> ToolContext:
        ctx = make_ctx()
        ctx.query_bus.execute.return_value = SimpleNamespace(  # type: ignore[attr-defined]
            applications=[], total=0, page=2, limit=10
        )
        return ctx

    async def test_always_binds_recruiter_and_job_from_ctx(self) -> None:
        ctx = self.ctx()
        out = json.loads(await create_get_applications_tool(ctx).ainvoke({"page": 2, "limit": 10}))
        query = query_of(ctx)
        assert isinstance(query, ListApplicationsByJobQuery)
        assert vars(query) == {
            "recruiter_id": "recruiter-1",
            "job_id": "job-1",
            "page": 2,
            "limit": 10,
        }
        assert out == {"applications": [], "total": 0, "page": 2, "limit": 10}

    async def test_defaults_page_and_limit_when_omitted(self) -> None:
        ctx = self.ctx()
        await create_get_applications_tool(ctx).ainvoke({})
        assert (query_of(ctx).page, query_of(ctx).limit) == (1, 20)


class TestGetCandidateTool:
    async def test_returns_the_analyzed_candidate_profile_when_found(self) -> None:
        ctx = make_ctx()
        ctx.cv_analysis_repository.find_candidate_by_user_id.return_value = make_candidate(  # type: ignore[attr-defined]
            headline="Backend Engineer", experience_years=3, summary="Solid backend engineer."
        )
        out = json.loads(await create_get_candidate_tool(ctx).ainvoke({"candidateId": "cand-1"}))
        ctx.cv_analysis_repository.find_candidate_by_user_id.assert_awaited_once_with(  # type: ignore[attr-defined]
            "cand-1", "job-1"
        )
        assert out == {
            "candidateId": "cand-1",
            "fullName": "Jane Doe",
            "headline": "Backend Engineer",
            "cvId": "cv-1",
            "skills": ["nestjs"],
            "experienceYears": 3,
            "education": [],
            "summary": "Solid backend engineer.",
        }

    async def test_reports_found_false_for_a_candidate_without_analysis(self) -> None:
        ctx = make_ctx()
        ctx.cv_analysis_repository.find_candidate_by_user_id.return_value = None  # type: ignore[attr-defined]
        out = json.loads(
            await create_get_candidate_tool(ctx).ainvoke({"candidateId": "cand-missing"})
        )
        assert out == {"found": False, "candidateId": "cand-missing"}

    async def test_passes_ctx_job_id_through(self) -> None:
        ctx = make_ctx(job_id="job-42")
        ctx.cv_analysis_repository.find_candidate_by_user_id.return_value = None  # type: ignore[attr-defined]
        await create_get_candidate_tool(ctx).ainvoke({"candidateId": "cand-never-applied"})
        ctx.cv_analysis_repository.find_candidate_by_user_id.assert_awaited_once_with(  # type: ignore[attr-defined]
            "cand-never-applied", "job-42"
        )

    async def test_a_candidate_bound_ctx_wins_over_the_models_input(self) -> None:
        ctx = make_ctx(candidate_id="cand-1")
        ctx.cv_analysis_repository.find_candidate_by_user_id.return_value = None  # type: ignore[attr-defined]
        out = json.loads(
            await create_get_candidate_tool(ctx).ainvoke({"candidateId": "someone-else"})
        )
        ctx.cv_analysis_repository.find_candidate_by_user_id.assert_awaited_once_with(  # type: ignore[attr-defined]
            "cand-1", "job-1"
        )
        assert out == {"found": False, "candidateId": "cand-1"}


class TestGetCvAnalysisTool:
    async def test_never_returns_extracted_text(self) -> None:
        ctx = make_ctx()
        analysis = CvAnalysis(cv_id="cv-1")
        analysis.mark_completed(
            summary="Backend engineer",
            skills=["nestjs"],
            experience_years=3,
            education=[],
            extracted_text="this candidate has a secret salary of $999,999",
            model="claude-sonnet-5",
        )
        ctx.cv_analysis_repository.find_by_cv_id_for_job.return_value = analysis  # type: ignore[attr-defined]
        out = json.loads(await create_get_cv_analysis_tool(ctx).ainvoke({"cvId": "cv-1"}))
        ctx.cv_analysis_repository.find_by_cv_id_for_job.assert_awaited_once_with("cv-1", "job-1")  # type: ignore[attr-defined]
        assert out == {
            "cvId": "cv-1",
            "summary": "Backend engineer",
            "skills": ["nestjs"],
            "experienceYears": 3,
            "education": [],
        }

    async def test_reports_found_false_for_a_cv_without_completed_analysis(self) -> None:
        ctx = make_ctx()
        ctx.cv_analysis_repository.find_by_cv_id_for_job.return_value = CvAnalysis(  # type: ignore[attr-defined]
            cv_id="cv-2", status=CvAnalysisStatus.PENDING
        )
        out = json.loads(await create_get_cv_analysis_tool(ctx).ainvoke({"cvId": "cv-2"}))
        assert out == {"found": False, "cvId": "cv-2"}

    async def test_reports_found_false_for_a_cv_whose_owner_never_applied(self) -> None:
        ctx = make_ctx()
        # The repository enforces the applicant-pool scoping, not this tool.
        ctx.cv_analysis_repository.find_by_cv_id_for_job.return_value = None  # type: ignore[attr-defined]
        out = json.loads(await create_get_cv_analysis_tool(ctx).ainvoke({"cvId": "cv-3"}))
        assert out == {"found": False, "cvId": "cv-3"}


class TestGetJobTool:
    async def test_always_resolves_ctx_job_id_ignoring_any_input(self) -> None:
        ctx = make_ctx()
        ctx.query_bus.execute.return_value = {"id": "job-1"}  # type: ignore[attr-defined]
        out = await create_get_job_tool(ctx).ainvoke({"jobId": "some-other-job"})
        query = query_of(ctx)
        assert isinstance(query, GetJobQuery)
        assert query.job_id == "job-1"
        assert json.loads(out) == {"id": "job-1"}

    def test_exposes_no_input_to_the_model(self) -> None:
        assert create_get_job_tool(make_ctx()).args == {}


class TestSearchCandidatesTool:
    @staticmethod
    def ctx(**overrides: Any) -> ToolContext:
        ctx = make_ctx(max_candidates=5, **overrides)
        ctx.cv_analysis_repository.search_candidate_pool.return_value = []  # type: ignore[attr-defined]
        return ctx

    @staticmethod
    def filters(ctx: ToolContext) -> Any:
        (filters,) = ctx.cv_analysis_repository.search_candidate_pool.call_args.args  # type: ignore[attr-defined]
        return filters

    async def test_normalizes_skills_and_clamps_the_limit_to_ctx(self) -> None:
        ctx = self.ctx()
        await create_search_candidates_tool(ctx).ainvoke(
            {"skills": [" NestJS ", "PostgreSQL", "nestjs"], "minExperienceYears": 2}
        )
        f = self.filters(ctx)
        assert (f.skills, f.min_experience_years, f.limit, f.job_id) == (
            ["nestjs", "postgresql"],
            2,
            5,
            "job-1",
        )

    async def test_defaults_to_no_skill_filter(self) -> None:
        ctx = self.ctx()
        await create_search_candidates_tool(ctx).ainvoke({})
        f = self.filters(ctx)
        assert (f.skills, f.min_experience_years, f.limit, f.job_id) == ([], None, 5, "job-1")

    async def test_scopes_the_search_to_the_job_in_ctx(self) -> None:
        ctx = self.ctx(job_id="job-42")
        await create_search_candidates_tool(ctx).ainvoke({})
        assert self.filters(ctx).job_id == "job-42"

    async def test_returns_the_rows_in_camel_case(self) -> None:
        ctx = self.ctx()
        ctx.cv_analysis_repository.search_candidate_pool.return_value = [make_candidate()]  # type: ignore[attr-defined]
        [row] = json.loads(await create_search_candidates_tool(ctx).ainvoke({}))
        assert row["candidateId"] == "cand-1"
        assert row["experienceYears"] == 2


class TestSubmissionSchemas:
    def test_the_model_sees_camel_case_field_names(self) -> None:
        # What bind_tools sends to the provider.
        def parameters(tool: Any) -> dict[str, Any]:
            return convert_to_openai_tool(tool)["function"]["parameters"]

        match = parameters(submit_matching_result_tool)["properties"]["matches"]["items"]
        assert set(match["properties"]) == {
            "candidateId",
            "score",
            "matchedSkills",
            "missingSkills",
            "reason",
        }
        assert set(parameters(submit_skill_suggestions_tool)["properties"]) == {"skillIds"}
        assert set(parameters(extract_cv_analysis_tool)["properties"]) == {
            "summary",
            "skills",
            "experienceYears",
            "education",
        }

    def test_an_integral_float_score_is_accepted_as_an_int(self) -> None:
        result = MatchingResult.model_validate(
            {
                "matches": [
                    {
                        "candidateId": "c",
                        "score": 88.0,
                        "matchedSkills": [],
                        "missingSkills": [],
                        "reason": "r",
                    }
                ]
            }
        )
        assert result.matches[0].score == 88

    @pytest.mark.parametrize("score", [88.5, -1, 101, "88"])
    def test_rejects_a_non_integral_or_out_of_range_score(self, score: Any) -> None:
        with pytest.raises(ValueError):
            MatchingResult.model_validate(
                {
                    "matches": [
                        {
                            "candidateId": "c",
                            "score": score,
                            "matchedSkills": [],
                            "missingSkills": [],
                            "reason": "r",
                        }
                    ]
                }
            )

    def test_experience_years_is_required_but_nullable(self) -> None:
        base = {"summary": "s", "skills": [], "education": []}
        assert CvAnalysisExtraction.model_validate({**base, "experienceYears": None})
        with pytest.raises(ValueError):
            CvAnalysisExtraction.model_validate(base)
        with pytest.raises(ValueError):
            CvAnalysisExtraction.model_validate({**base, "experienceYears": 61})
