"""The agents' explicit tool allow-lists, built per request from an already
authorized ToolContext. An agent binds exactly these to the model (plus, for
matching, the never-executed submit_matching_result) and builds its graph's
ToolNode from exactly this list: nothing outside it can ever run."""

from __future__ import annotations

from langchain_core.tools import BaseTool

from app.modules.ai.tools.ai_tool import ToolContext
from app.modules.ai.tools.get_applications_tool import create_get_applications_tool
from app.modules.ai.tools.get_candidate_tool import create_get_candidate_tool
from app.modules.ai.tools.get_cv_analysis_tool import create_get_cv_analysis_tool
from app.modules.ai.tools.get_job_tool import create_get_job_tool
from app.modules.ai.tools.search_candidates_tool import create_search_candidates_tool


class MatchingToolRegistry:
    """RecruitmentAgent's tools (candidate matching)."""

    def __init__(self, context: ToolContext) -> None:
        self.tools: list[BaseTool] = [
            create_get_job_tool(context),
            create_search_candidates_tool(context),
            create_get_candidate_tool(context),
            create_get_cv_analysis_tool(context),
            create_get_applications_tool(context),
        ]


class ScreeningToolRegistry:
    """ScreeningAgent's tools — deliberately fewer: exactly one job and one
    candidate are in scope (both bound into the ToolContext), so
    search_candidates and get_applications have no place here."""

    def __init__(self, context: ToolContext) -> None:
        self.tools: list[BaseTool] = [
            create_get_job_tool(context),
            create_get_candidate_tool(context),
            create_get_cv_analysis_tool(context),
        ]
