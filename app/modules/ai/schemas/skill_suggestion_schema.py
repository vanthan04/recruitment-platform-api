from __future__ import annotations

from app.modules.ai.schemas.base import OutputSchema, submission_tool


class SkillSuggestion(OutputSchema):
    """The one shape a skill-suggestion call is trusted through. ``skill_ids`` are
    cross-checked against the real taxonomy in SkillSuggestionService — an id
    not in it is dropped, never trusted (as matching drops unknown candidates)."""

    skill_ids: list[str]


SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME = "submit_skill_suggestions"

# Forced via `tool_choice` (see SkillSuggestionService) — never executed.
submit_skill_suggestions_tool = submission_tool(
    SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME,
    "Submit the ids of every skill from the provided taxonomy that applies to this job.",
    SkillSuggestion,
    "Suggestions recorded.",
)
