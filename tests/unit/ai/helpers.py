"""Shared fakes for the ai unit tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, create_autospec

from langchain_core.messages import AIMessage

from app.modules.ai.domain.repositories.cv_analysis_repository import (
    CandidateSearchResult,
    ICvAnalysisRepository,
)


class _BoundModel:
    def __init__(self, responses: list[AIMessage | dict[str, Any]]) -> None:
        self._responses = responses
        self.calls: list[list[Any]] = []

    async def ainvoke(self, messages: list[Any], *_: Any, **__: Any) -> AIMessage:
        response = self._responses[min(len(self.calls), len(self._responses) - 1)]
        self.calls.append(messages)
        if isinstance(response, AIMessage):
            return response.model_copy()
        # A fresh message per call (distinct id), as a real model returns:
        # LangGraph's messages reducer upserts by id.
        return AIMessage(
            content=response.get("content", ""), tool_calls=response.get("tool_calls", [])
        )


class FakeChatModel:
    """Stands in for BaseChatModel: ``bind_tools()`` returns a runnable whose
    ``ainvoke`` replays canned responses, one per call (the last one repeats)."""

    def __init__(self, responses: list[AIMessage | dict[str, Any]]) -> None:
        self.bound = _BoundModel(responses)
        self.bind_calls: list[tuple[list[Any], dict[str, Any]]] = []

    def bind_tools(self, tools: list[Any], **kwargs: Any) -> _BoundModel:
        self.bind_calls.append((tools, kwargs))
        return self.bound


def tool_call(name: str, args: dict[str, Any] | None = None, call_id: str | None = None) -> dict:
    return {
        "content": "",
        "tool_calls": [
            {"name": name, "args": args or {}, "id": call_id or f"call-{name}", "type": "tool_call"}
        ],
    }


def text(content: str) -> dict:
    return {"content": content, "tool_calls": []}


def tool_call_message(name: str, args: dict[str, Any]) -> AIMessage:
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": "call-1", "type": "tool_call"}]
    )


def make_cv_analysis_repository() -> AsyncMock:
    return create_autospec(ICvAnalysisRepository, instance=True)


def make_candidate(**overrides: Any) -> CandidateSearchResult:
    fields: dict[str, Any] = {
        "candidate_id": "cand-1",
        "full_name": "Jane Doe",
        "headline": None,
        "cv_id": "cv-1",
        "skills": ["nestjs"],
        "experience_years": 2,
        "education": [],
        "summary": None,
    }
    fields.update(overrides)
    return CandidateSearchResult(**fields)
