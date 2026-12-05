from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel

from app.modules.ai.tools.ai_tool import ToolContext, to_tool_output
from app.modules.job.application.queries.get_job_query import GetJobQuery


class _NoInput(BaseModel):
    pass


def create_get_job_tool(ctx: ToolContext) -> BaseTool:
    """The job being matched, through the job module's own GetJobQuery. Always
    ``ctx.job_id`` — the job the caller was authorized against: the empty input
    schema leaves the model nothing to control, so it can never wander off to
    an unrelated job."""

    async def run() -> str:
        job = await ctx.query_bus.execute(GetJobQuery(ctx.job_id))
        return to_tool_output(job)

    return StructuredTool.from_function(
        coroutine=run,
        name="get_job",
        description=(
            "Retrieve full details of the job posting being matched: title, description, "
            "required skills, level, employment type, and location."
        ),
        args_schema=_NoInput,
    )
