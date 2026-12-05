"""Port of the NestJS chat specs for the domain layer (entities, status value
objects) and the pure application helpers (system-message text, the read-only
mapping, ensure_conversation_open)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    UnauthorizedDomainException,
)
from app.modules.application.domain.value_objects.application_status import ApplicationStatus
from app.modules.chat.application.mappers.conversation_response_mapper import (
    ConversationDtoContext,
    ConversationResponseMapper,
)
from app.modules.chat.application.ports.user_lookup_port import ChatUserLookupResult
from app.modules.chat.application.utils.ensure_conversation_open import ensure_conversation_open
from app.modules.chat.application.utils.system_message_text import (
    application_status_changed_text,
    application_status_system_message_key,
)
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ChatApplicationNotFoundException,
    ConversationClosedException,
    SystemMessageNotDeletableException,
)
from app.modules.chat.domain.value_objects.chat_eligible_application_status import (
    CHAT_CLOSED_APPLICATION_STATUSES,
    CHAT_ELIGIBLE_APPLICATION_STATUSES,
    is_chat_closed_application_status,
    is_chat_eligible_application_status,
)
from app.modules.chat.domain.value_objects.message_type import MessageType
from tests.unit.chat.helpers import application_lookup, make_conversation

ELIGIBLE = ["SHORTLISTED", "INTERVIEW", "OFFER", "HIRED"]
CLOSED = ["REJECTED", "WITHDRAWN"]


def make_message(**overrides: Any) -> Message:
    fields: dict[str, Any] = {
        "conversation_id": "conv-1",
        "sender_id": "sender-1",
        "content": "Hello there",
        "client_message_id": "client-1",
    }
    fields.update(overrides)
    return Message(**fields)


# ─── Conversation entity ─────────────────────────────────────


class TestConversation:
    def test_candidate_and_recruiter_are_members(self) -> None:
        conversation = make_conversation()
        assert conversation.is_member("candidate-1")
        assert conversation.is_member("recruiter-1")
        assert not conversation.is_member("someone-else")

    def test_ensure_member_refuses_a_non_member(self) -> None:
        with pytest.raises(UnauthorizedDomainException):
            make_conversation().ensure_member("someone-else")

    def test_other_participant_of_the_candidate_is_the_recruiter(self) -> None:
        assert make_conversation().other_participant_id("candidate-1") == "recruiter-1"

    def test_other_participant_of_the_recruiter_is_the_candidate(self) -> None:
        assert make_conversation().other_participant_id("recruiter-1") == "candidate-1"

    def test_other_participant_refuses_a_non_member(self) -> None:
        with pytest.raises(UnauthorizedDomainException):
            make_conversation().other_participant_id("someone-else")

    def test_touch_updates_last_message_at(self) -> None:
        conversation = make_conversation(last_message_at=None)
        at = datetime(2026, 1, 1, tzinfo=UTC)
        conversation.touch(at)
        assert conversation.last_message_at is at


# ─── Message entity ──────────────────────────────────────────


class TestMessage:
    def test_ensure_sender_accepts_the_sender(self) -> None:
        make_message(sender_id="sender-1").ensure_sender("sender-1")

    def test_ensure_sender_refuses_another_user(self) -> None:
        with pytest.raises(UnauthorizedDomainException):
            make_message(sender_id="sender-1").ensure_sender("sender-2")

    def test_edit_updates_a_text_message(self) -> None:
        message = make_message(message_type=MessageType.TEXT)
        message.edit("Updated content")
        assert message.content == "Updated content"

    def test_edit_trims_the_content(self) -> None:
        message = make_message()
        message.edit("  edited  ")
        assert message.content == "edited"

    def test_edit_refuses_a_non_text_message(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_message(message_type=MessageType.IMAGE).edit("Updated")

    def test_edit_refuses_empty_content(self) -> None:
        with pytest.raises(BusinessRuleViolationException):
            make_message().edit("   ")

    def test_edit_refuses_a_deleted_message(self) -> None:
        message = make_message()
        message.soft_delete()
        with pytest.raises(BusinessRuleViolationException):
            message.edit("Updated")

    def test_soft_delete_marks_it_deleted(self) -> None:
        message = make_message()
        message.soft_delete()
        assert message.is_deleted
        assert message.deleted_at is not None

    def test_soft_delete_refuses_an_already_deleted_message(self) -> None:
        message = make_message()
        message.soft_delete()
        with pytest.raises(BusinessRuleViolationException):
            message.soft_delete()

    def test_soft_delete_refuses_a_system_message_and_leaves_it_intact(self) -> None:
        message = make_message(message_type=MessageType.SYSTEM)
        with pytest.raises(SystemMessageNotDeletableException):
            message.soft_delete()
        assert not message.is_deleted

    def test_display_content_is_the_real_content_while_not_deleted(self) -> None:
        assert make_message(content="Real content").display_content() == "Real content"

    def test_display_content_is_masked_once_deleted(self) -> None:
        message = make_message(content="Secret content")
        message.soft_delete()
        assert "Secret content" not in message.display_content()


# ─── Chat-eligible / closed application statuses ─────────────


@pytest.mark.parametrize("status", ELIGIBLE)
def test_eligible_status_allows(status: str) -> None:
    assert is_chat_eligible_application_status(status)


@pytest.mark.parametrize("status", ["APPLIED", "SCREENING", *CLOSED, "", "unknown"])
def test_eligible_status_refuses(status: str) -> None:
    assert not is_chat_eligible_application_status(status)


def test_eligible_statuses_exist_in_the_application_pipeline() -> None:
    known = {s.value for s in ApplicationStatus}
    assert set(CHAT_ELIGIBLE_APPLICATION_STATUSES) <= known


@pytest.mark.parametrize("status", CLOSED)
def test_closed_status_closes(status: str) -> None:
    assert is_chat_closed_application_status(status)


@pytest.mark.parametrize("status", ["APPLIED", "SCREENING", *ELIGIBLE])
def test_closed_status_stays_open(status: str) -> None:
    assert not is_chat_closed_application_status(status)


def test_closed_statuses_are_real_and_never_eligible() -> None:
    known = {s.value for s in ApplicationStatus}
    for status in CHAT_CLOSED_APPLICATION_STATUSES:
        assert status in known
        assert status not in CHAT_ELIGIBLE_APPLICATION_STATUSES


# ─── ConversationResponseMapper — isReadOnly ─────────────────


def to_dto(application_status: str):  # type: ignore[no-untyped-def]
    return ConversationResponseMapper.to_dto(
        make_conversation(),
        ConversationDtoContext(
            job_title="Backend Developer",
            application_status=application_status,
            other_participant=ChatUserLookupResult(
                id="recruiter-1", full_name="Recruiter One", avatar_url=None, role="RECRUITER"
            ),
            last_message=None,
            unread_count=0,
            other_last_read_at=None,
        ),
    )


@pytest.mark.parametrize("status", CLOSED)
def test_mapper_is_read_only_once_the_application_ended(status: str) -> None:
    assert to_dto(status).is_read_only is True


@pytest.mark.parametrize("status", ELIGIBLE)
def test_mapper_is_writable_while_the_application_runs(status: str) -> None:
    assert to_dto(status).is_read_only is False


def test_mapper_is_writable_when_the_status_could_not_be_resolved() -> None:
    # List/get queries fall back to "" when the application lookup misses —
    # that must not silently lock a conversation (the write path re-checks).
    assert to_dto("").is_read_only is False


# ─── ensure_conversation_open ────────────────────────────────


@pytest.mark.parametrize("status", ELIGIBLE)
async def test_ensure_open_passes_while_the_application_runs(status: str) -> None:
    assert await ensure_conversation_open(application_lookup(status), "app-1") is None


@pytest.mark.parametrize("status", CLOSED)
async def test_ensure_open_refuses_once_the_application_ended(status: str) -> None:
    with pytest.raises(ConversationClosedException):
        await ensure_conversation_open(application_lookup(status), "app-1")


async def test_ensure_open_refuses_a_missing_application() -> None:
    with pytest.raises(ChatApplicationNotFoundException):
        await ensure_conversation_open(application_lookup(None), "app-1")


async def test_ensure_open_looks_up_the_given_application() -> None:
    lookup = application_lookup("INTERVIEW")
    await ensure_conversation_open(lookup, "app-42")
    lookup.find_by_id.assert_awaited_once_with("app-42")


# ─── System-message text ─────────────────────────────────────


def test_status_text_names_the_status_in_vietnamese() -> None:
    assert (
        application_status_changed_text("INTERVIEW")
        == 'Đơn ứng tuyển đã chuyển sang trạng thái "Phỏng vấn".'
    )
    assert (
        application_status_changed_text("REJECTED")
        == 'Đơn ứng tuyển đã chuyển sang trạng thái "Đã từ chối".'
    )


def test_status_text_has_a_real_label_for_every_pipeline_status() -> None:
    for status in ApplicationStatus:
        assert f'"{status.value}"' not in application_status_changed_text(status.value)


def test_status_text_falls_back_to_the_raw_status() -> None:
    assert (
        application_status_changed_text("SOMETHING_NEW")
        == 'Đơn ứng tuyển đã chuyển sang trạng thái "SOMETHING_NEW".'
    )


def test_system_message_key_is_stable_and_distinct() -> None:
    key = application_status_system_message_key("app-1", "INTERVIEW")
    assert application_status_system_message_key("app-1", "INTERVIEW") == key
    assert application_status_system_message_key("app-2", "INTERVIEW") != key
    assert application_status_system_message_key("app-1", "OFFER") != key
