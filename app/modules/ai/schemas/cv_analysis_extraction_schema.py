from __future__ import annotations

from pydantic import Field

from app.modules.ai.schemas.base import OutputSchema, submission_tool


class CvAnalysisExtraction(OutputSchema):
    """The one shape a CV-analysis extraction call is trusted through (see
    CvAnalysisService)."""

    summary: str = Field(max_length=1000)
    skills: list[str]
    # Required but nullable, like zod's `.nullable()` without `.optional()`.
    experience_years: float | None = Field(ge=0, le=60)
    education: list[str]


EXTRACT_CV_ANALYSIS_TOOL_NAME = "extract_cv_analysis"

# Forced via `tool_choice` — a one-shot call, never executed.
extract_cv_analysis_tool = submission_tool(
    EXTRACT_CV_ANALYSIS_TOOL_NAME,
    "Report the structured analysis extracted from this CV text.",
    CvAnalysisExtraction,
    "Analysis recorded.",
)
