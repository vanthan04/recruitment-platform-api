from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, ConfigDict

from app.modules.ai.tools.ai_tool import ToolContext, to_tool_output


class GetCandidateInput(BaseModel):
    model_config = ConfigDict(strict=True)

    candidateId: str  # noqa: N815 - the model's wire name


def create_get_candidate_tool(ctx: ToolContext) -> BaseTool:
    """Only what matching needs (name, headline, analyzed skills/experience/
    education/summary) — never email, phone, birth date or gender, never a CV
    file key or download URL.

    When ``ctx.candidate_id`` is set (screening: one candidate in scope) it wins
    over the model's input; for matching the model's input is used. Either way
    ``ctx.job_id`` scopes the lookup to that job's applicants: a candidate who
    never applied resolves to "not found", as in search_candidates."""

    async def run(candidateId: str) -> str:  # noqa: N803
        candidate_id = ctx.candidate_id or candidateId
        candidate = await ctx.cv_analysis_repository.find_candidate_by_user_id(
            candidate_id, ctx.job_id
        )
        if candidate is None:
            return to_tool_output({"found": False, "candidateId": candidate_id})
        return to_tool_output(candidate.to_json())

    return StructuredTool.from_function(
        coroutine=run,
        name="get_candidate",
        description=(
            "Retrieve one candidate's profile summary and analyzed CV skills/experience/"
            "education for closer evaluation. Only works for candidates who applied to this job."
        ),
        args_schema=GetCandidateInput,
    )
