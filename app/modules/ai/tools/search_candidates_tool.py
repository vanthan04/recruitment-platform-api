from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from app.modules.ai.domain.entities.cv_analysis import normalize_skills
from app.modules.ai.domain.repositories.cv_analysis_repository import CandidateSearchFilters
from app.modules.ai.tools.ai_tool import ToolContext, to_tool_output


class SearchCandidatesInput(BaseModel):
    model_config = ConfigDict(strict=True)

    skills: list[str] | None = Field(
        None, description='Skill names to match against, e.g. ["NestJS", "PostgreSQL"].'
    )
    minExperienceYears: float | None = Field(  # noqa: N815 - the model's wire name
        None, description="Minimum years of professional experience required."
    )


def create_search_candidates_tool(ctx: ToolContext) -> BaseTool:
    """The deterministic filtering tool: only candidates whose CV analysis is
    COMPLETED, through ICvAnalysisRepository. The pool size is always
    ``ctx.max_candidates`` (AI_MAX_CANDIDATES) whatever the model asks for, and
    ``ctx.job_id`` (never the model's input) scopes it to the job's applicants."""

    async def run(
        skills: list[str] | None = None,
        minExperienceYears: float | None = None,  # noqa: N803
    ) -> str:
        rows = await ctx.cv_analysis_repository.search_candidate_pool(
            CandidateSearchFilters(
                skills=normalize_skills(skills or []),
                min_experience_years=minExperienceYears,
                limit=ctx.max_candidates,
                job_id=ctx.job_id,
            )
        )
        return to_tool_output([row.to_json() for row in rows])

    return StructuredTool.from_function(
        coroutine=run,
        name="search_candidates",
        description=(
            "Search this job's applicant pool by required skills and minimum years of "
            "experience. Returns only applicants with a completed CV analysis. Use the job's "
            "own required skills (from get_job) as the primary filter."
        ),
        args_schema=SearchCandidatesInput,
    )
