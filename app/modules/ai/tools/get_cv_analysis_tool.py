from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, ConfigDict

from app.modules.ai.tools.ai_tool import ToolContext, to_tool_output


class GetCvAnalysisInput(BaseModel):
    model_config = ConfigDict(strict=True)

    cvId: str  # noqa: N815 - the model's wire name


def create_get_cv_analysis_tool(ctx: ToolContext) -> BaseTool:
    """The structured analysis only — never ``extracted_text`` (the raw CV text):
    re-feeding the whole document would waste tokens and widen the
    prompt-injection surface for nothing.

    Scoped to ``ctx.job_id``'s applicants like get_candidate: a CV whose owner
    never applied to this job resolves to "not found" even if it exists, since
    a CV id could be guessed or hallucinated by the model."""

    async def run(cvId: str) -> str:  # noqa: N803
        analysis = await ctx.cv_analysis_repository.find_by_cv_id_for_job(cvId, ctx.job_id)
        if analysis is None or not analysis.is_searchable:
            return to_tool_output({"found": False, "cvId": cvId})
        return to_tool_output(
            {
                "cvId": analysis.cv_id,
                "summary": analysis.summary,
                "skills": analysis.skills,
                "experienceYears": analysis.experience_years,
                "education": analysis.education,
            }
        )

    return StructuredTool.from_function(
        coroutine=run,
        name="get_cv_analysis",
        description=(
            "Retrieve one CV's structured analysis (summary, skills, experience years, "
            "education) by CV id."
        ),
        args_schema=GetCvAnalysisInput,
    )
