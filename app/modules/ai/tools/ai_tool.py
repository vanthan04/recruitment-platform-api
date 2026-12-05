from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from app.common.cqrs.bus import QueryBus
from app.common.dtos.api_response import to_jsonable
from app.modules.ai.domain.repositories.cv_analysis_repository import ICvAnalysisRepository


@dataclass(frozen=True, kw_only=True)
class ToolContext:
    """What every tool closure is built with — never derived from model input.
    ``recruiter_id``/``job_id`` come from the already authenticated, already
    ownership-checked request (see AiMatchingService); a tool never takes them
    as model-controlled arguments."""

    query_bus: QueryBus
    cv_analysis_repository: ICvAnalysisRepository
    recruiter_id: str
    job_id: str
    max_candidates: int
    candidate_id: str | None = None
    """Set only when exactly one candidate is the subject of the conversation
    (screening Q&A): get_candidate then always uses it, whatever id the model
    passes — the same "never trust the model for a scope we already know" rule
    as get_job's job id. ``None`` for matching, where the candidate genuinely
    varies call to call and must come from search results."""


def to_tool_output(value: Any) -> str:
    """``JSON.stringify`` of a tool result, in the API's wire format (camelCase,
    ISO dates, unset fields left out)."""
    return json.dumps(to_jsonable(value), ensure_ascii=False)
