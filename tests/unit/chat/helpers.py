"""Shared builders for the chat unit tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, create_autospec

from app.modules.chat.application.ports.application_lookup_port import (
    ChatApplicationLookupResult,
    IChatApplicationLookupPort,
)
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.message import Message


def make_conversation(**overrides: Any) -> Conversation:
    fields: dict[str, Any] = {
        "id": "conv-1",
        "job_id": "job-1",
        "application_id": "app-1",
        "candidate_id": "candidate-1",
        "recruiter_id": "recruiter-1",
    }
    fields.update(overrides)
    return Conversation(**fields)


def make_message(**overrides: Any) -> Message:
    fields: dict[str, Any] = {
        "id": "msg-1",
        "conversation_id": "conv-1",
        "sender_id": "candidate-1",
        "content": "hi",
        "client_message_id": "c-1",
    }
    fields.update(overrides)
    return Message(**fields)


def make_application(status: str = "INTERVIEW", **overrides: Any) -> ChatApplicationLookupResult:
    fields: dict[str, Any] = {
        "id": "app-1",
        "status": status,
        "user_id": "candidate-1",
        "job_id": "job-1",
    }
    fields.update(overrides)
    return ChatApplicationLookupResult(**fields)


def application_lookup(status: str | None) -> AsyncMock:
    lookup = create_autospec(IChatApplicationLookupPort, instance=True)
    lookup.find_by_id.return_value = None if status is None else make_application(status)
    return lookup
