from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, ConfigDict

from app.modules.ai.tools.ai_tool import ToolContext, to_tool_output
from app.modules.application.application.queries.list_applications_by_job_query import (
    ListApplicationsByJobQuery,
)


class GetApplicationsInput(BaseModel):
    model_config = ConfigDict(strict=True)

    page: int | None = None
    limit: int | None = None


def create_get_applications_tool(ctx: ToolContext) -> BaseTool:
    """The existing ListApplicationsByJobQuery as-is — it already checks that the
    recruiter owns the job, so even a misconfiguration upstream cannot expose
    another recruiter's applications. Recruiter and job always come from ``ctx``,
    and this tool never changes an application."""

    async def run(page: int | None = None, limit: int | None = None) -> str:
        result = await ctx.query_bus.execute(
            ListApplicationsByJobQuery(
                ctx.recruiter_id,
                ctx.job_id,
                page if page is not None else 1,
                limit if limit is not None else 20,
            )
        )
        return to_tool_output(
            {
                "applications": result.applications,
                "total": result.total,
                "page": result.page,
                "limit": result.limit,
            }
        )

    return StructuredTool.from_function(
        coroutine=run,
        name="get_applications",
        description=(
            "List existing applications for the job being matched (candidates who already "
            "applied), read-only."
        ),
        args_schema=GetApplicationsInput,
    )
