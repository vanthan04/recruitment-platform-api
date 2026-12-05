from __future__ import annotations

from typing import Annotated

from pydantic import Field, StringConstraints

from app.modules.ai.schemas.base import OutputSchema, submission_tool

_Bullet = Annotated[str, StringConstraints(max_length=300)]


class JobDraft(OutputSchema):
    """The one shape a job-draft call is trusted through. Free-text drafting
    content, not a claim about a real record — so only shape and bounds are
    checked (no id cross-check as for matching/skill suggestion)."""

    title: str = Field(max_length=150)
    description: str = Field(max_length=5000)
    requirements: list[_Bullet] = Field(max_length=20)
    benefits: list[_Bullet] = Field(max_length=20)


SUBMIT_JOB_DRAFT_TOOL_NAME = "submit_job_draft"

# Forced via `tool_choice` (see JobDraftService) — never executed.
submit_job_draft_tool = submission_tool(
    SUBMIT_JOB_DRAFT_TOOL_NAME,
    "Submit the drafted job posting content.",
    JobDraft,
    "Draft recorded.",
)
