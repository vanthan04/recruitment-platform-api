"""HTTP contract of /conversations and /messages, plus the Socket.IO handshake
of the /ws namespace through the same ASGI app the server runs."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from unittest.mock import AsyncMock, create_autospec

import pytest
from fastapi.testclient import TestClient

from app.bootstrap import create_api_app, with_realtime
from app.common.enums.user_role import UserRole
from app.modules.chat.application.ports.application_lookup_port import (
    ChatApplicationLookupResult,
    IChatApplicationLookupPort,
)
from app.modules.chat.application.ports.chat_notification_port import IChatNotificationPort
from app.modules.chat.application.ports.job_lookup_port import (
    ChatJobLookupResult,
    IChatJobLookupPort,
)
from app.modules.chat.application.ports.user_lookup_port import (
    ChatUserLookupResult,
    IChatUserLookupPort,
)
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.repositories.conversation_repository import (
    FindOrCreateConversationResult,
    IConversationRepository,
    PaginatedConversationRows,
)
from app.modules.chat.domain.repositories.message_repository import (
    IMessageRepository,
    MessagePage,
)
from app.modules.permission.application.permissions_service import PermissionsService

from .conftest import SETTINGS, FakePermissionsService, bearer

APP_ID = "3f1c2b6e-5d7a-4c1e-9b2f-0a1b2c3d4e5f"
CONV_ID = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"
CLIENT_MSG_ID = "b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"
WHEN = datetime(2026, 1, 1, tzinfo=UTC)


def make_conversation() -> Conversation:
    return Conversation(
        id=CONV_ID,
        job_id="job-1",
        application_id=APP_ID,
        candidate_id="candidate-1",
        recruiter_id="recruiter-1",
        created_at=WHEN,
        updated_at=WHEN,
    )


def make_message(**overrides) -> Message:  # type: ignore[no-untyped-def]
    fields = {
        "id": "msg-1",
        "conversation_id": CONV_ID,
        "sender_id": "candidate-1",
        "content": "hello",
        "client_message_id": CLIENT_MSG_ID,
        "created_at": WHEN,
        "updated_at": WHEN,
    }
    fields.update(overrides)
    return Message(**fields)


@dataclass
class Chat:
    conversations: AsyncMock
    messages: AsyncMock
    applications: AsyncMock
    jobs: AsyncMock
    users: AsyncMock
    notifications: AsyncMock


def chat_mocks() -> Chat:
    chat = Chat(
        conversations=create_autospec(IConversationRepository, instance=True),
        messages=create_autospec(IMessageRepository, instance=True),
        applications=create_autospec(IChatApplicationLookupPort, instance=True),
        jobs=create_autospec(IChatJobLookupPort, instance=True),
        users=create_autospec(IChatUserLookupPort, instance=True),
        notifications=create_autospec(IChatNotificationPort, instance=True),
    )
    chat.conversations.find_by_id.return_value = make_conversation()
    chat.conversations.find_membership.return_value = None
    chat.conversations.find_many_for_user.return_value = PaginatedConversationRows(
        items=[], total=0
    )
    chat.messages.find_by_client_message_id.return_value = None
    chat.messages.find_last_message.return_value = None
    chat.messages.find_by_id.return_value = make_message()

    async def echo(message: Message) -> Message:
        return message

    chat.messages.create_and_touch_conversation.side_effect = echo
    chat.messages.update.side_effect = echo
    chat.applications.find_by_id.return_value = ChatApplicationLookupResult(
        id=APP_ID, status="INTERVIEW", user_id="candidate-1", job_id="job-1"
    )
    chat.jobs.find_by_id.return_value = ChatJobLookupResult(
        id="job-1", title="Backend Developer", posted_by_id="recruiter-1", company_id="company-1"
    )
    chat.users.find_by_id.return_value = ChatUserLookupResult(
        id="candidate-1", full_name="Candidate One", avatar_url=None, role="CANDIDATE"
    )
    return chat


def override_chat(container, chat: Chat) -> None:  # type: ignore[no-untyped-def]
    container.override(IConversationRepository, chat.conversations)
    container.override(IMessageRepository, chat.messages)
    container.override(IChatApplicationLookupPort, chat.applications)
    container.override(IChatJobLookupPort, chat.jobs)
    container.override(IChatUserLookupPort, chat.users)
    container.override(IChatNotificationPort, chat.notifications)


@pytest.fixture
def chat(client: TestClient) -> Chat:
    mocks = chat_mocks()
    override_chat(client.app.state.container, mocks)  # type: ignore[attr-defined]
    return mocks


def candidate() -> dict[str, str]:
    return bearer("candidate-1", UserRole.CANDIDATE)


# ─── /conversations ──────────────────────────────────────────


def test_create_conversation(client: TestClient, chat: Chat) -> None:
    chat.conversations.find_or_create_for_application.return_value = FindOrCreateConversationResult(
        conversation=make_conversation(), created=True
    )

    response = client.post(
        "/api/v1/conversations", json={"applicationId": APP_ID}, headers=bearer("recruiter-1")
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Conversation ready"
    data = body["data"]
    assert list(data) == [
        "id",
        "status",
        "jobId",
        "jobTitle",
        "applicationId",
        "applicationStatus",
        "isReadOnly",
        "candidateId",
        "recruiterId",
        "otherParticipant",
        "lastMessage",
        "unreadCount",
        "otherLastReadAt",
        "lastMessageAt",
        "createdAt",
    ]
    assert data["status"] == "ACTIVE"
    assert data["jobTitle"] == "Backend Developer"
    assert data["isReadOnly"] is False
    assert data["otherParticipant"] == {
        "id": "candidate-1",
        "fullName": "Candidate One",
        "avatarUrl": None,
        "role": "CANDIDATE",
    }
    assert data["createdAt"] == "2026-01-01T00:00:00.000Z"


def test_candidate_cannot_create_a_conversation(client: TestClient, chat: Chat) -> None:
    response = client.post(
        "/api/v1/conversations", json={"applicationId": APP_ID}, headers=candidate()
    )
    assert response.status_code == 403


def test_create_conversation_validates_the_application_id(client: TestClient, chat: Chat) -> None:
    response = client.post(
        "/api/v1/conversations", json={"applicationId": "nope"}, headers=bearer("recruiter-1")
    )
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "applicationId must be a UUID"


def test_create_conversation_for_an_unshortlisted_application(
    client: TestClient, chat: Chat
) -> None:
    chat.applications.find_by_id.return_value = ChatApplicationLookupResult(
        id=APP_ID, status="APPLIED", user_id="candidate-1", job_id="job-1"
    )
    response = client.post(
        "/api/v1/conversations", json={"applicationId": APP_ID}, headers=bearer("recruiter-1")
    )
    assert response.status_code == 400
    assert response.json()["code"] == "CHAT_APPLICATION_NOT_ACCEPTED"


def test_list_conversations(client: TestClient, chat: Chat) -> None:
    response = client.get("/api/v1/conversations?page=2&limit=5", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["metadata"] == {"total": 0, "page": 2, "limit": 5}
    chat.conversations.find_many_for_user.assert_awaited_once_with("candidate-1", 2, 5)


def test_unread_count(client: TestClient, chat: Chat) -> None:
    chat.messages.count_unread_for_user.return_value = 4
    response = client.get("/api/v1/conversations/unread-count", headers=candidate())
    assert response.status_code == 200
    assert response.json()["data"] == {"count": 4}


def test_get_conversation_as_a_non_member(client: TestClient, chat: Chat) -> None:
    response = client.get(f"/api/v1/conversations/{CONV_ID}", headers=bearer("stranger"))
    assert response.status_code == 403
    assert response.json()["code"] == "CHAT_NOT_MEMBER"


def test_get_missing_conversation(client: TestClient, chat: Chat) -> None:
    chat.conversations.find_by_id.return_value = None
    response = client.get(f"/api/v1/conversations/{CONV_ID}", headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "CHAT_CONVERSATION_NOT_FOUND"


def test_list_messages(client: TestClient, chat: Chat) -> None:
    chat.messages.find_page.return_value = MessagePage(items=[make_message()], next_cursor="msg-1")

    response = client.get(f"/api/v1/conversations/{CONV_ID}/messages", headers=candidate())

    assert response.status_code == 200
    body = response.json()
    assert body["metadata"] == {"nextCursor": "msg-1"}
    assert list(body["data"][0]) == [
        "id",
        "conversationId",
        "senderId",
        "content",
        "messageType",
        "clientMessageId",
        "isDeleted",
        "attachments",
        "createdAt",
        "updatedAt",
    ]
    chat.messages.find_page.assert_awaited_once_with(CONV_ID, None, 30)


def test_list_messages_validates_the_cursor_and_limit(client: TestClient, chat: Chat) -> None:
    url = f"/api/v1/conversations/{CONV_ID}/messages"
    assert client.get(f"{url}?cursor=nope", headers=candidate()).status_code == 400
    assert client.get(f"{url}?limit=101", headers=candidate()).status_code == 400


def test_send_message(client: TestClient, chat: Chat) -> None:
    response = client.post(
        f"/api/v1/conversations/{CONV_ID}/messages",
        json={"content": "  hello  ", "clientMessageId": CLIENT_MSG_ID},
        headers=candidate(),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Message sent"
    assert body["data"]["content"] == "hello"
    assert body["data"]["messageType"] == "TEXT"
    assert body["data"]["isDeleted"] is False


def test_send_message_reports_nested_attachment_errors(client: TestClient, chat: Chat) -> None:
    response = client.post(
        f"/api/v1/conversations/{CONV_ID}/messages",
        json={
            "content": "",
            "clientMessageId": CLIENT_MSG_ID,
            "attachments": [{"fileName": "a.pdf", "fileKey": "https://x.test/a.pdf"}],
        },
        headers=candidate(),
    )
    assert response.status_code == 400
    message = response.json()["message"]
    assert "attachments.0.fileKey must be a storage key returned by the upload endpoint" in message
    assert "attachments.0.mimeType should not be empty" in message


def test_send_a_system_message_is_rejected(client: TestClient, chat: Chat) -> None:
    response = client.post(
        f"/api/v1/conversations/{CONV_ID}/messages",
        json={"content": "x", "clientMessageId": CLIENT_MSG_ID, "messageType": "SYSTEM"},
        headers=candidate(),
    )
    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_send_into_a_closed_conversation(client: TestClient, chat: Chat) -> None:
    chat.applications.find_by_id.return_value = ChatApplicationLookupResult(
        id=APP_ID, status="REJECTED", user_id="candidate-1", job_id="job-1"
    )
    response = client.post(
        f"/api/v1/conversations/{CONV_ID}/messages",
        json={"content": "hi", "clientMessageId": CLIENT_MSG_ID},
        headers=candidate(),
    )
    assert response.status_code == 400
    assert response.json()["code"] == "CHAT_CONVERSATION_CLOSED"


def test_mark_read(client: TestClient, chat: Chat) -> None:
    response = client.post(f"/api/v1/conversations/{CONV_ID}/read", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Conversation marked as read"
    assert body["data"] is None
    chat.conversations.mark_member_read.assert_awaited_once()


def test_conversations_require_authentication(client: TestClient, chat: Chat) -> None:
    assert client.get("/api/v1/conversations").status_code == 401


# ─── /messages ───────────────────────────────────────────────


def test_edit_message(client: TestClient, chat: Chat) -> None:
    response = client.patch(
        "/api/v1/messages/msg-1", json={"content": "edited"}, headers=candidate()
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Message updated"
    assert body["data"]["content"] == "edited"


def test_edit_someone_elses_message(client: TestClient, chat: Chat) -> None:
    response = client.patch(
        "/api/v1/messages/msg-1", json={"content": "edited"}, headers=bearer("recruiter-1")
    )
    assert response.status_code == 403
    assert response.json()["code"] == "CHAT_NOT_SENDER"


def test_edit_requires_content(client: TestClient, chat: Chat) -> None:
    response = client.patch("/api/v1/messages/msg-1", json={}, headers=candidate())
    assert response.status_code == 400
    # @MaxLength runs on a missing value too (no @IsOptional), as in Nest.
    assert response.json()["message"] == (
        "content must be shorter than or equal to 5000 characters, "
        "content should not be empty, content must be a string"
    )


def test_delete_message(client: TestClient, chat: Chat) -> None:
    response = client.delete("/api/v1/messages/msg-1", headers=candidate())
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Message deleted"
    assert body["data"]["isDeleted"] is True
    assert body["data"]["content"] == "Tin nhắn này đã bị xoá"
    assert body["data"]["attachments"] == []


def test_delete_missing_message(client: TestClient, chat: Chat) -> None:
    chat.messages.find_by_id.return_value = None
    response = client.delete("/api/v1/messages/msg-1", headers=candidate())
    assert response.status_code == 404
    assert response.json()["code"] == "CHAT_MESSAGE_NOT_FOUND"


# ─── Socket.IO /ws handshake ─────────────────────────────────


@pytest.fixture
def realtime() -> Iterator[TestClient]:
    app = create_api_app(SETTINGS, run_scheduler=False)
    app.state.container.override(PermissionsService, FakePermissionsService())
    override_chat(app.state.container, chat_mocks())
    with TestClient(with_realtime(app)) as test_client:
        yield test_client


def _packets(body: str) -> list[str]:
    # Engine.IO v4 polling joins packets with the record separator.
    return body.split("\x1e")


def _open_namespace(client: TestClient, cookie: str | None) -> list[str]:
    # The namespace sees the environ of the Engine.IO handshake (this first GET),
    # which is where a browser's cookies arrive.
    headers = {"Cookie": cookie} if cookie else {}
    opened = client.get("/socket.io/?EIO=4&transport=polling", headers=headers)
    assert opened.status_code == 200
    sid = json.loads(opened.text[1:])["sid"]
    url = f"/socket.io/?EIO=4&transport=polling&sid={sid}"
    assert client.post(url, content="40/ws,", headers=headers).status_code == 200
    return _packets(client.get(url, headers=headers).text)


def test_socket_connects_with_the_access_token_cookie(realtime: TestClient) -> None:
    token = bearer("candidate-1", UserRole.CANDIDATE)["Authorization"].removeprefix("Bearer ")
    packets = _open_namespace(realtime, f"access_token={token}")
    assert packets[0].startswith("40/ws,{")
    assert not any(p.startswith(("44/ws", "41/ws", '42/ws,["error"')) for p in packets)


def test_socket_without_a_cookie_gets_an_error_then_a_disconnect(realtime: TestClient) -> None:
    packets = _open_namespace(realtime, None)
    assert packets[0].startswith("40/ws,")
    assert '42/ws,["error",{"message":"Unauthorized"}]' in packets
    assert packets[-1].startswith("41/ws,")  # then the server disconnects the socket
