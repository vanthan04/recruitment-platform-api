from __future__ import annotations

from pydantic import Field

from app.modules.ai.schemas.base import OutputSchema, WholeNumber, submission_tool


class CandidateMatch(OutputSchema):
    candidate_id: str
    score: WholeNumber = Field(ge=0, le=100)
    matched_skills: list[str]
    missing_skills: list[str]
    reason: str = Field(max_length=500)


class MatchingResult(OutputSchema):
    """The only shape the matching agent's final answer is trusted through
    (see RecruitmentAgent): validated, never parsed from free text, and never
    partially trusted when it fails."""

    matches: list[CandidateMatch]


SUBMIT_MATCHING_RESULT_TOOL_NAME = "submit_matching_result"

# The agent's terminal "tool": calling it is how the model submits its answer
# instead of ending its turn with plain text. Bound to the model, deliberately
# left out of the graph's ToolNode (see RecruitmentAgent) — it never runs.
submit_matching_result_tool = submission_tool(
    SUBMIT_MATCHING_RESULT_TOOL_NAME,
    "Submit your final ranked candidate matches for this job. Call this exactly once, "
    "when you are done evaluating candidates.",
    MatchingResult,
    "Result submitted.",
)
