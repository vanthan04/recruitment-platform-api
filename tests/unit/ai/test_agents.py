"""Port of recruitment.agent.spec.ts and screening.agent.spec.ts."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.modules.ai.agents.recruitment_agent import RecruitmentAgent
from app.modules.ai.agents.screening_agent import ScreeningAgent, ScreeningTurn
from app.modules.ai.domain.exceptions.ai_exceptions import (
    AiProviderException,
    InvalidAiOutputException,
)
from app.modules.ai.schemas.matching_result_schema import SUBMIT_MATCHING_RESULT_TOOL_NAME
from app.modules.ai.tools.ai_tool import ToolContext
from app.modules.ai.tools.tool_registries import MatchingToolRegistry, ScreeningToolRegistry
from tests.unit.ai.helpers import (
    FakeChatModel,
    make_candidate,
    make_cv_analysis_repository,
    text,
    tool_call,
)

VALID_MATCH: dict[str, Any] = {
    "candidateId": "cand-1",
    "score": 90,
    "matchedSkills": ["NestJS"],
    "missingSkills": [],
    "reason": "Great fit.",
}


def matching_registry() -> MatchingToolRegistry:
    repo = make_cv_analysis_repository()
    repo.search_candidate_pool.return_value = [make_candidate()]
    return MatchingToolRegistry(
        ToolContext(
            query_bus=AsyncMock(),
            cv_analysis_repository=repo,
            recruiter_id="recruiter-1",
            job_id="job-1",
            max_candidates=30,
        )
    )


def screening_registry() -> ScreeningToolRegistry:
    repo = make_cv_analysis_repository()
    repo.find_candidate_by_user_id.return_value = make_candidate()
    query_bus = AsyncMock()
    query_bus.execute.return_value = {"id": "job-1"}
    return ScreeningToolRegistry(
        ToolContext(
            query_bus=query_bus,
            cv_analysis_repository=repo,
            recruiter_id="recruiter-1",
            job_id="job-1",
            candidate_id="cand-1",
            max_candidates=1,
        )
    )


class TestRecruitmentAgent:
    async def test_runs_a_tool_call_feeds_it_back_and_returns_the_validated_submission(
        self,
    ) -> None:
        model = FakeChatModel(
            [
                tool_call("search_candidates"),
                tool_call(SUBMIT_MATCHING_RESULT_TOOL_NAME, {"matches": [VALID_MATCH]}),
            ]
        )
        result = await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]
        assert [m.model_dump(by_alias=True) for m in result.matches] == [VALID_MATCH]
        # The tool result went back to the model on the second call.
        assert any(
            getattr(m, "type", None) == "tool" and "cand-1" in m.content
            for m in model.bound.calls[1]
        )

    async def test_survives_a_tool_outside_the_registry_and_can_still_submit(self) -> None:
        model = FakeChatModel(
            [
                tool_call("delete_everything"),
                tool_call(SUBMIT_MATCHING_RESULT_TOOL_NAME, {"matches": []}),
            ]
        )
        result = await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]
        assert result.matches == []

    async def test_rejects_a_submission_failing_schema_validation(self) -> None:
        model = FakeChatModel(
            [
                tool_call(
                    SUBMIT_MATCHING_RESULT_TOOL_NAME,
                    {"matches": [{"candidateId": "cand-1", "score": 999}]},
                )
            ]
        )
        with pytest.raises(InvalidAiOutputException):
            await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]

    async def test_drops_a_candidate_id_no_tool_returned_in_this_run(self) -> None:
        model = FakeChatModel(
            [
                tool_call("search_candidates"),
                tool_call(
                    SUBMIT_MATCHING_RESULT_TOOL_NAME,
                    {"matches": [VALID_MATCH, {**VALID_MATCH, "candidateId": "fabricated-id"}]},
                ),
            ]
        )
        result = await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]
        assert [m.candidate_id for m in result.matches] == ["cand-1"]

    async def test_ending_the_turn_without_submitting_is_invalid_output(self) -> None:
        model = FakeChatModel([text("no comment")])
        with pytest.raises(InvalidAiOutputException):
            await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]

    async def test_exceeding_the_tool_call_round_budget_is_a_provider_error(self) -> None:
        model = FakeChatModel([tool_call("search_candidates")])
        with pytest.raises(AiProviderException):
            await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]

    async def test_binds_the_registry_tools_plus_the_submission_tool(self) -> None:
        model = FakeChatModel([tool_call(SUBMIT_MATCHING_RESULT_TOOL_NAME, {"matches": []})])
        await RecruitmentAgent(model).run(matching_registry(), 30)  # type: ignore[arg-type]
        tools, _ = model.bind_calls[0]
        assert [t.name for t in tools] == [
            "get_job",
            "search_candidates",
            "get_candidate",
            "get_cv_analysis",
            "get_applications",
            SUBMIT_MATCHING_RESULT_TOOL_NAME,
        ]


class TestScreeningAgent:
    async def test_calls_a_tool_then_answers_with_plain_text(self) -> None:
        model = FakeChatModel(
            [
                tool_call("get_candidate", call_id="call-1"),
                text("Yes, the candidate has 3 years of NestJS experience."),
            ]
        )
        answer = await ScreeningAgent(model).ask(  # type: ignore[arg-type]
            screening_registry(), "Does this candidate know NestJS?"
        )
        assert answer == "Yes, the candidate has 3 years of NestJS experience."

    async def test_answers_directly_without_a_tool_call(self) -> None:
        model = FakeChatModel([text("I need to look up the candidate first — let me check.")])
        answer = await ScreeningAgent(model).ask(screening_registry(), "Hello?")  # type: ignore[arg-type]
        assert answer == "I need to look up the candidate first — let me check."

    async def test_an_empty_final_answer_is_invalid_output(self) -> None:
        model = FakeChatModel([text("   ")])
        with pytest.raises(InvalidAiOutputException):
            await ScreeningAgent(model).ask(  # type: ignore[arg-type]
                screening_registry(), "Does this candidate know NestJS?"
            )

    async def test_exceeding_the_tool_call_round_budget_is_a_provider_error(self) -> None:
        model = FakeChatModel([tool_call("get_candidate", call_id="call-1")])
        with pytest.raises(AiProviderException):
            await ScreeningAgent(model).ask(  # type: ignore[arg-type]
                screening_registry(), "Does this candidate know NestJS?"
            )

    async def test_prior_turns_reach_the_model_before_the_question(self) -> None:
        model = FakeChatModel([text("Yes.")])
        await ScreeningAgent(model).ask(  # type: ignore[arg-type]
            screening_registry(),
            "And PostgreSQL?",
            [
                ScreeningTurn(role="user", content="Does this candidate know NestJS?"),
                ScreeningTurn(role="assistant", content="Yes."),
            ],
        )
        sent = [(m.type, m.content) for m in model.bound.calls[0]]
        assert sent[1:] == [
            ("human", "Does this candidate know NestJS?"),
            ("ai", "Yes."),
            ("human", "And PostgreSQL?"),
        ]
