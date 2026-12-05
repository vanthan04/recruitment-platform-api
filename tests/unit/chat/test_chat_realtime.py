"""Port of the NestJS chat specs for the realtime/infrastructure side: the
Socket.IO gateway, WS payload validation, the two event listeners and the
send/read rate limiter."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from app.common.cqrs.bus import CommandBus
from app.common.security.jwt_service import JwtService
from app.modules.application.infrastructure.events.application_status_changed_event import (
    ApplicationStatusChangedEvent,
)
from app.modules.application.infrastructure.events.application_withdrawn_event import (
    ApplicationWithdrawnEvent,
)
from app.modules.chat.application.commands.create_message_command import CreateMessageCommand
from app.modules.chat.application.commands.create_system_message_command import (
    CreateSystemMessageCommand,
)
from app.modules.chat.application.commands.mark_conversation_read_command import (
    MarkConversationReadCommand,
)
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.ports.chat_notification_port import (
    ChatNotificationMetadata,
    IChatNotificationPort,
)
from app.modules.chat.domain.exceptions.chat_exceptions import ConversationNotFoundException
from app.modules.chat.domain.repositories.conversation_repository import (
    ConversationListRow,
    IConversationRepository,
    PaginatedConversationRows,
)
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_deleted_event import MessageDeletedEvent
from app.modules.chat.infrastructure.events.message_sent_event import MessageSentEvent
from app.modules.chat.infrastructure.events.message_updated_event import MessageUpdatedEvent
from app.modules.chat.infrastructure.gateways import ws_auth
from app.modules.chat.infrastructure.gateways.chat_gateway import ChatGateway
from app.modules.chat.infrastructure.gateways.ws_validate import (
    WsValidationException,
    get_safe_error_message,
    validate_ws_payload,
)
from app.modules.chat.infrastructure.listeners.application_status_system_message_listener import (
    ApplicationStatusSystemMessageListener,
)
from app.modules.chat.infrastructure.listeners.chat_events_listener import ChatEventsListener
from app.modules.chat.infrastructure.services import chat_rate_limiter_service
from app.modules.chat.infrastructure.services.chat_presence_service import ChatPresenceService
from app.modules.chat.infrastructure.services.chat_rate_limiter_service import (
    ChatRateLimiterService,
)
from app.modules.chat.presentation.dtos.chat_dtos import ConversationIdWsDto, SendMessageWsDto
from app.modules.user.application.events.user_session_revoked_event import (
    UserSessionRevokedEvent,
)
from tests.factories import make_settings
from tests.unit.chat.helpers import make_conversation, make_message

SETTINGS = make_settings()
CONVERSATION_ID = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"
CLIENT_MESSAGE_ID = "b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"
GENERIC_ERROR = "Something went wrong, please try again"


def message_dto(**overrides: Any):  # type: ignore[no-untyped-def]
    return MessageResponseMapper.to_dto(make_message(**overrides))


# ─── ChatGateway ─────────────────────────────────────────────


class Harness:
    """A ChatGateway with python-socketio's server-facing calls replaced by mocks
    (the Nest spec's fake ``client``/``server``)."""

    def __init__(self) -> None:
        self.commands = create_autospec(CommandBus, instance=True)
        self.conversations = create_autospec(IConversationRepository, instance=True)
        self.conversations.find_many_for_user.return_value = PaginatedConversationRows(
            items=[], total=0
        )
        self.rate_limiter = create_autospec(ChatRateLimiterService, instance=True)
        self.rate_limiter.consume_send_quota.return_value = True
        self.rate_limiter.consume_read_quota.return_value = True
        self.presence = ChatPresenceService()
        self.gateway = ChatGateway(
            SETTINGS,
            JwtService(),
            self.commands,
            self.conversations,
            self.presence,
            self.rate_limiter,
        )
        self.sessions: dict[str, dict[str, Any]] = {}
        g = self.gateway
        g.emit = AsyncMock()  # type: ignore[method-assign]
        g.enter_room = AsyncMock()  # type: ignore[method-assign]
        g.leave_room = AsyncMock()  # type: ignore[method-assign]
        g.save_session = AsyncMock(side_effect=self._save)  # type: ignore[method-assign]
        g.get_session = AsyncMock(side_effect=lambda sid: self.sessions.get(sid, {}))  # type: ignore[method-assign]

    async def _save(self, sid: str, session: dict[str, Any]) -> None:
        self.sessions[sid] = session

    def as_user(self, sid: str, user_id: str) -> str:
        self.sessions[sid] = {"userId": user_id, "role": "CANDIDATE"}
        return sid

    def emitted(self, event: str) -> list[Any]:
        return [c for c in self.gateway.emit.await_args_list if c.args[0] == event]  # type: ignore[attr-defined]


@pytest.fixture
def h() -> Harness:
    harness = Harness()
    harness.as_user("socket-1", "candidate-1")
    return harness


def access_cookie(user_id: str = "candidate-1", role: str = "CANDIDATE") -> str:
    token = JwtService().sign(
        {"sub": user_id, "email": f"{user_id}@example.test", "role": role},
        secret=SETTINGS.jwt_secret,
        expires_in=SETTINGS.jwt_expiration,
    )
    return f"theme=dark; {ws_auth.ACCESS_TOKEN_COOKIE}={token}"


class TestGatewayConnection:
    async def test_authenticates_from_the_cookie_and_joins_the_user_room(self) -> None:
        h = Harness()
        h.conversations.find_many_for_user.return_value = PaginatedConversationRows(
            items=[ConversationListRow(make_conversation(), MagicMock(), None)], total=1
        )

        accepted = await h.gateway.on_connect("sid-a", {"HTTP_COOKIE": access_cookie()})

        assert accepted is True
        assert h.sessions["sid-a"] == {"userId": "candidate-1", "role": "CANDIDATE"}
        h.gateway.enter_room.assert_awaited_once_with("sid-a", "user:candidate-1")  # type: ignore[attr-defined]
        assert h.presence.is_online("candidate-1")
        # Coming online is announced to the other participant of each conversation.
        [online] = h.emitted("user:online")
        assert online.args[1] == {"userId": "candidate-1"}
        assert online.kwargs["room"] == "user:recruiter-1"

    async def test_a_second_socket_of_the_same_user_does_not_reannounce(self) -> None:
        h = Harness()
        await h.gateway.on_connect("sid-a", {"HTTP_COOKIE": access_cookie()})
        await h.gateway.on_connect("sid-b", {"HTTP_COOKIE": access_cookie()})
        assert h.conversations.find_many_for_user.await_count == 1

    @pytest.mark.parametrize(
        "cookie",
        [None, "theme=dark", f"{ws_auth.ACCESS_TOKEN_COOKIE}=not-a-jwt"],
        ids=["no-cookie", "no-token", "bad-token"],
    )
    async def test_rejects_an_unauthenticated_handshake(self, cookie: str | None) -> None:
        h = Harness()
        environ = {} if cookie is None else {"HTTP_COOKIE": cookie}

        accepted = await h.gateway.on_connect("sid-a", environ)

        assert accepted is False
        h.gateway.emit.assert_awaited_once_with(  # type: ignore[attr-defined]
            "error", {"message": "Unauthorized"}, to="sid-a"
        )
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]
        assert "sid-a" not in h.sessions


class TestGatewayTyping:
    async def test_broadcasts_to_the_conversation_room_for_a_member(self, h: Harness) -> None:
        h.conversations.find_by_id.return_value = make_conversation()

        await h.gateway.on_typing_start("socket-1", {"conversationId": CONVERSATION_ID})

        h.gateway.emit.assert_awaited_once_with(  # type: ignore[attr-defined]
            "typing:start",
            {"conversationId": CONVERSATION_ID, "userId": "candidate-1"},
            room=f"conversation:{CONVERSATION_ID}",
            skip_sid="socket-1",
        )

    async def test_typing_stop_uses_its_own_event_name(self, h: Harness) -> None:
        h.conversations.find_by_id.return_value = make_conversation()
        await h.gateway.on_typing_stop("socket-1", {"conversationId": CONVERSATION_ID})
        assert len(h.emitted("typing:stop")) == 1

    async def test_no_broadcast_for_a_non_member(self, h: Harness) -> None:
        h.conversations.find_by_id.return_value = make_conversation(
            candidate_id="someone-else", recruiter_id="and-someone-else"
        )
        await h.gateway.on_typing_start("socket-1", {"conversationId": CONVERSATION_ID})
        h.gateway.emit.assert_not_called()  # type: ignore[attr-defined]

    async def test_no_broadcast_when_the_conversation_id_is_invalid(self, h: Harness) -> None:
        await h.gateway.on_typing_start("socket-1", {"conversationId": "not-a-uuid"})
        h.conversations.find_by_id.assert_not_called()
        h.gateway.emit.assert_not_called()  # type: ignore[attr-defined]


class TestGatewayMessageSend:
    PAYLOAD = {
        "conversationId": CONVERSATION_ID,
        "clientMessageId": CLIENT_MESSAGE_ID,
        "content": "hello",
    }

    async def test_reports_the_validation_message_for_a_malformed_payload(self, h: Harness) -> None:
        await h.gateway.on_message_send(
            "socket-1", {"conversationId": "not-a-uuid", "content": "hi"}
        )

        h.commands.execute.assert_not_called()
        [error] = h.emitted("message:error")
        assert "conversationId" in error.args[1]["message"]
        assert "clientMessageId" not in error.args[1]  # undefined -> dropped

    async def test_forwards_a_domain_exception_message_verbatim(self, h: Harness) -> None:
        h.commands.execute.side_effect = ConversationNotFoundException("conv-1")

        await h.gateway.on_message_send("socket-1", self.PAYLOAD)

        h.gateway.emit.assert_awaited_once_with(  # type: ignore[attr-defined]
            "message:error",
            {
                "clientMessageId": CLIENT_MESSAGE_ID,
                "message": ConversationNotFoundException("conv-1").message,
            },
            to="socket-1",
        )

    async def test_hides_a_raw_internal_error(self, h: Harness) -> None:
        h.commands.execute.side_effect = RuntimeError(
            "Unique constraint failed on the fields: (`conversationId`)"
        )

        await h.gateway.on_message_send("socket-1", self.PAYLOAD)

        h.gateway.emit.assert_awaited_once_with(  # type: ignore[attr-defined]
            "message:error",
            {"clientMessageId": CLIENT_MESSAGE_ID, "message": GENERIC_ERROR},
            to="socket-1",
        )

    async def test_acks_a_valid_payload(self, h: Harness) -> None:
        h.commands.execute.return_value = message_dto()

        await h.gateway.on_message_send("socket-1", self.PAYLOAD)

        [ack] = h.emitted("message:ack")
        assert ack.kwargs == {"to": "socket-1"}
        assert ack.args[1]["clientMessageId"] == CLIENT_MESSAGE_ID
        assert ack.args[1]["message"]["id"] == "msg-1"
        assert ack.args[1]["message"]["messageType"] == "TEXT"  # wire JSON, not the DTO
        command: CreateMessageCommand = h.commands.execute.await_args.args[0]
        assert (command.sender_id, command.conversation_id, command.content) == (
            "candidate-1",
            CONVERSATION_ID,
            "hello",
        )
        assert command.message_type == MessageType.TEXT

    async def test_rate_limited_send_is_refused_without_dispatching(self, h: Harness) -> None:
        h.rate_limiter.consume_send_quota.return_value = False

        await h.gateway.on_message_send("socket-1", self.PAYLOAD)

        h.commands.execute.assert_not_called()
        [error] = h.emitted("message:error")
        assert "Too many" in error.args[1]["message"]

    async def test_rate_limit_is_keyed_by_the_user_not_the_socket(self, h: Harness) -> None:
        h.commands.execute.return_value = message_dto()
        h.as_user("socket-9", "candidate-42")

        await h.gateway.on_message_send("socket-9", self.PAYLOAD)

        h.rate_limiter.consume_send_quota.assert_awaited_once_with("candidate-42")


class TestGatewaySubscribeAndRead:
    async def test_subscribe_joins_the_conversation_room_for_a_member(self, h: Harness) -> None:
        h.conversations.find_by_id.return_value = make_conversation()
        await h.gateway.on_subscribe("socket-1", {"conversationId": CONVERSATION_ID})
        h.gateway.enter_room.assert_awaited_once_with(  # type: ignore[attr-defined]
            "socket-1", f"conversation:{CONVERSATION_ID}"
        )

    async def test_subscribe_refuses_a_non_member(self, h: Harness) -> None:
        h.conversations.find_by_id.return_value = make_conversation(candidate_id="x")
        await h.gateway.on_subscribe("socket-1", {"conversationId": CONVERSATION_ID})
        h.gateway.enter_room.assert_not_called()  # type: ignore[attr-defined]
        [error] = h.emitted("error")
        assert error.args[1] == {"message": "Not a member of this conversation"}

    async def test_read_marks_read_and_tells_the_room(self, h: Harness) -> None:
        await h.gateway.on_message_read("socket-1", {"conversationId": CONVERSATION_ID})

        command = h.commands.execute.await_args.args[0]
        assert isinstance(command, MarkConversationReadCommand)
        assert (command.user_id, command.conversation_id) == ("candidate-1", CONVERSATION_ID)
        [read] = h.emitted("message:read")
        assert read.args[1]["userId"] == "candidate-1"
        assert read.args[1]["readAt"].endswith("Z")
        assert read.kwargs == {"room": f"conversation:{CONVERSATION_ID}"}

    async def test_rate_limited_read_is_refused(self, h: Harness) -> None:
        h.rate_limiter.consume_read_quota.return_value = False
        await h.gateway.on_message_read("socket-1", {"conversationId": CONVERSATION_ID})
        h.commands.execute.assert_not_called()
        assert len(h.emitted("error")) == 1


class TestGatewayDisconnect:
    async def test_clears_the_quota_once_the_last_socket_disconnects(self) -> None:
        h = Harness()
        h.as_user("socket-a", "candidate-1")
        h.presence.add_socket("candidate-1", "socket-a")

        await h.gateway.on_disconnect("socket-a")

        h.rate_limiter.clear_in_memory_quota.assert_called_once_with("candidate-1")

    async def test_keeps_the_quota_while_another_socket_is_connected(self) -> None:
        h = Harness()
        h.as_user("socket-a", "candidate-1")
        h.as_user("socket-b", "candidate-1")
        h.presence.add_socket("candidate-1", "socket-a")
        h.presence.add_socket("candidate-1", "socket-b")

        await h.gateway.on_disconnect("socket-a")
        h.rate_limiter.clear_in_memory_quota.assert_not_called()

        await h.gateway.on_disconnect("socket-b")
        h.rate_limiter.clear_in_memory_quota.assert_called_once_with("candidate-1")


class TestGatewayBroadcasts:
    AUDIENCE = ["conversation:conv-1", "user:candidate-1", "user:recruiter-1"]

    async def test_new_message(self, h: Harness) -> None:
        dto = message_dto()
        await h.gateway.handle_message_sent(
            MessageSentEvent(
                message=dto,
                conversation_id="conv-1",
                sender_id="candidate-1",
                recipient_id="recruiter-1",
                job_title="T",
                preview="hi",
            )
        )
        [call] = h.emitted("message:new")
        assert call.args[1]["id"] == "msg-1"
        assert call.kwargs == {"to": self.AUDIENCE}

    async def test_edit_goes_to_the_room_and_both_personal_rooms(self, h: Harness) -> None:
        await h.gateway.handle_message_updated(
            MessageUpdatedEvent(
                message=message_dto(),
                conversation_id="conv-1",
                sender_id="candidate-1",
                recipient_id="recruiter-1",
            )
        )
        [call] = h.emitted("message:updated")
        assert call.kwargs == {"to": self.AUDIENCE}

    async def test_delete_goes_to_the_room_and_both_personal_rooms(self, h: Harness) -> None:
        await h.gateway.handle_message_deleted(
            MessageDeletedEvent(
                message=message_dto(),
                conversation_id="conv-1",
                sender_id="candidate-1",
                recipient_id="recruiter-1",
            )
        )
        [call] = h.emitted("message:deleted")
        assert call.kwargs == {"to": self.AUDIENCE}

    async def test_session_revoked_disconnects_every_socket_of_the_user(self, h: Harness) -> None:
        server = MagicMock()
        server.manager.get_participants.return_value = iter([("sid-a", "e1"), ("sid-b", "e2")])
        server.disconnect = AsyncMock()
        h.gateway.server = server

        await h.gateway.handle_session_revoked(UserSessionRevokedEvent("candidate-1"))

        server.manager.get_participants.assert_called_once_with("/ws", "user:candidate-1")
        assert [c.args[0] for c in server.disconnect.await_args_list] == ["sid-a", "sid-b"]
        assert all(c.kwargs == {"namespace": "/ws"} for c in server.disconnect.await_args_list)


# ─── validate_ws_payload / get_safe_error_message ────────────


class TestValidateWsPayload:
    def test_returns_the_dto_for_a_valid_payload(self) -> None:
        result = validate_ws_payload(ConversationIdWsDto, {"conversationId": CONVERSATION_ID})
        assert isinstance(result, ConversationIdWsDto)
        assert result.conversation_id == CONVERSATION_ID

    def test_missing_required_field(self) -> None:
        with pytest.raises(WsValidationException) as raised:
            validate_ws_payload(ConversationIdWsDto, {})
        assert raised.value.message == (
            "conversationId should not be empty; conversationId must be a UUID"
        )

    def test_non_uuid_conversation_id(self) -> None:
        with pytest.raises(WsValidationException) as raised:
            validate_ws_payload(ConversationIdWsDto, {"conversationId": "not-a-uuid"})
        assert raised.value.message == "conversationId must be a UUID"

    def test_unexpected_extra_field(self) -> None:
        with pytest.raises(WsValidationException) as raised:
            validate_ws_payload(
                ConversationIdWsDto,
                {"conversationId": CONVERSATION_ID, "__proto__": {"polluted": True}},
            )
        assert raised.value.message == "property __proto__ should not exist"

    @pytest.mark.parametrize("payload", [None, "text", ["a"]])
    def test_non_object_payload(self, payload: Any) -> None:
        with pytest.raises(WsValidationException):
            validate_ws_payload(ConversationIdWsDto, payload)

    def test_unknown_properties_are_reported_first(self) -> None:
        with pytest.raises(WsValidationException) as raised:
            validate_ws_payload(
                SendMessageWsDto, {"conversationId": "x", "content": "hi", "extra": 1}
            )
        assert raised.value.message.startswith("property extra should not exist; ")

    def test_nested_attachment_errors_are_not_reported_over_ws(self) -> None:
        payload = {
            "conversationId": CONVERSATION_ID,
            "clientMessageId": CLIENT_MESSAGE_ID,
            "content": "",
            "attachments": [{"fileName": "a.pdf"}],
        }
        with pytest.raises(WsValidationException) as raised:
            validate_ws_payload(SendMessageWsDto, payload)
        assert raised.value.message == "Invalid payload"


class TestSafeErrorMessage:
    def test_domain_exception_is_forwarded(self) -> None:
        error = ConversationNotFoundException("conv-1")
        assert get_safe_error_message(error) == error.message

    def test_ws_validation_exception_is_forwarded(self) -> None:
        assert get_safe_error_message(WsValidationException("bad field")) == "bad field"

    def test_raw_error_is_replaced(self) -> None:
        assert get_safe_error_message(RuntimeError("Unique constraint failed")) == GENERIC_ERROR

    def test_other_exception_types_are_replaced(self) -> None:
        assert get_safe_error_message(TypeError("a raw throw")) == GENERIC_ERROR


# ─── ApplicationStatusSystemMessageListener ──────────────────


class TestStatusSystemMessageListener:
    EVENT = ApplicationStatusChangedEvent(
        application_id="app-1",
        candidate_id="candidate-1",
        job_id="job-1",
        job_title="Backend Dev",
        status="INTERVIEW",
    )
    WITHDRAWN = ApplicationWithdrawnEvent(
        application_id="app-1", candidate_id="candidate-1", job_id="job-1"
    )

    @pytest.fixture
    def conversations(self) -> AsyncMock:
        repo = create_autospec(IConversationRepository, instance=True)
        repo.find_by_application_id.return_value = make_conversation()
        return repo

    @pytest.fixture
    def commands(self) -> AsyncMock:
        return create_autospec(CommandBus, instance=True)

    @pytest.fixture
    def listener(self, conversations, commands):  # type: ignore[no-untyped-def]
        return ApplicationStatusSystemMessageListener(conversations, commands)

    async def test_posts_a_status_line_attributed_to_the_recruiter(
        self, listener, conversations, commands
    ) -> None:  # type: ignore[no-untyped-def]
        await listener.handle_status_changed(self.EVENT)

        conversations.find_by_application_id.assert_awaited_once_with("app-1")
        commands.execute.assert_awaited_once()
        command = commands.execute.await_args.args[0]
        assert isinstance(command, CreateSystemMessageCommand)
        assert vars(command) == {
            "conversation_id": "conv-1",
            "sender_id": "recruiter-1",
            "content": 'Đơn ứng tuyển đã chuyển sang trạng thái "Phỏng vấn".',
            "client_message_id": "system:application-status:app-1:INTERVIEW",
        }

    async def test_nothing_when_no_conversation_was_opened(
        self, listener, conversations, commands
    ) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_application_id.return_value = None
        await listener.handle_status_changed(self.EVENT)
        commands.execute.assert_not_called()

    async def test_swallows_a_failure_to_post(self, listener, commands) -> None:  # type: ignore[no-untyped-def]
        commands.execute.side_effect = RuntimeError("db down")
        assert await listener.handle_status_changed(self.EVENT) is None

    async def test_swallows_a_failure_to_look_up(self, listener, conversations) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_application_id.side_effect = RuntimeError("db down")
        assert await listener.handle_status_changed(self.EVENT) is None

    async def test_withdrawn_line_is_attributed_to_the_candidate(self, listener, commands) -> None:  # type: ignore[no-untyped-def]
        await listener.handle_withdrawn(self.WITHDRAWN)

        commands.execute.assert_awaited_once()
        command = commands.execute.await_args.args[0]
        assert isinstance(command, CreateSystemMessageCommand)
        assert vars(command) == {
            "conversation_id": "conv-1",
            "sender_id": "candidate-1",
            "content": 'Đơn ứng tuyển đã chuyển sang trạng thái "Đã rút đơn".',
            "client_message_id": "system:application-status:app-1:WITHDRAWN",
        }

    async def test_withdrawn_does_nothing_without_a_conversation(
        self, listener, conversations, commands
    ) -> None:  # type: ignore[no-untyped-def]
        conversations.find_by_application_id.return_value = None
        await listener.handle_withdrawn(self.WITHDRAWN)
        commands.execute.assert_not_called()

    async def test_withdrawn_swallows_a_failure(self, listener, commands) -> None:  # type: ignore[no-untyped-def]
        commands.execute.side_effect = RuntimeError("db down")
        assert await listener.handle_withdrawn(self.WITHDRAWN) is None


# ─── ChatEventsListener ──────────────────────────────────────


class TestChatEventsListener:
    @staticmethod
    def event(**message_overrides: Any) -> MessageSentEvent:
        return MessageSentEvent(
            message=message_dto(**message_overrides),
            conversation_id="conversation-1",
            sender_id="sender-1",
            recipient_id="recipient-1",
            job_title="Senior Backend Engineer",
            preview="Hey, are you available for a call?",
        )

    @pytest.fixture
    def presence(self) -> MagicMock:
        return create_autospec(ChatPresenceService, instance=True)

    @pytest.fixture
    def notifications(self) -> AsyncMock:
        return create_autospec(IChatNotificationPort, instance=True)

    @pytest.fixture
    def listener(self, presence, notifications):  # type: ignore[no-untyped-def]
        return ChatEventsListener(presence, notifications)

    async def test_skips_an_online_recipient(self, listener, presence, notifications) -> None:  # type: ignore[no-untyped-def]
        presence.is_online.return_value = True
        await listener.handle_message_sent(self.event())
        notifications.notify_new_message.assert_not_called()

    async def test_skips_a_system_line_even_for_an_offline_recipient(
        self, listener, presence, notifications
    ) -> None:  # type: ignore[no-untyped-def]
        presence.is_online.return_value = False
        await listener.handle_message_sent(self.event(message_type=MessageType.SYSTEM))
        notifications.notify_new_message.assert_not_called()

    async def test_notifies_an_offline_recipient(self, listener, presence, notifications) -> None:  # type: ignore[no-untyped-def]
        presence.is_online.return_value = False

        await listener.handle_message_sent(self.event())

        notifications.notify_new_message.assert_awaited_once()
        recipient, title, body, metadata = notifications.notify_new_message.await_args.args
        assert (recipient, title) == ("recipient-1", "Tin nhắn mới")
        assert "Senior Backend Engineer" in body
        assert metadata == ChatNotificationMetadata(
            conversation_id="conversation-1", message_id="msg-1"
        )
        assert metadata.to_dict() == {"conversationId": "conversation-1", "messageId": "msg-1"}

    async def test_a_failed_notification_does_not_raise(
        self, listener, presence, notifications
    ) -> None:  # type: ignore[no-untyped-def]
        presence.is_online.return_value = False
        notifications.notify_new_message.side_effect = RuntimeError("mail provider down")
        assert await listener.handle_message_sent(self.event()) is None


# ─── ChatRateLimiterService ──────────────────────────────────


class TestRateLimiterInMemory:
    @pytest.fixture
    def limiter(self) -> ChatRateLimiterService:
        return ChatRateLimiterService(None)

    async def exhaust_send(self, limiter: ChatRateLimiterService) -> None:
        for _ in range(20):
            assert await limiter.consume_send_quota("user-1") is True

    async def test_sends_up_to_the_limit(self, limiter: ChatRateLimiterService) -> None:
        await self.exhaust_send(limiter)
        assert await limiter.consume_send_quota("user-1") is False

    async def test_reads_up_to_the_limit(self, limiter: ChatRateLimiterService) -> None:
        for _ in range(30):
            assert await limiter.consume_read_quota("user-1") is True
        assert await limiter.consume_read_quota("user-1") is False

    async def test_send_and_read_budgets_are_independent(
        self, limiter: ChatRateLimiterService
    ) -> None:
        await self.exhaust_send(limiter)
        assert await limiter.consume_send_quota("user-1") is False
        assert await limiter.consume_read_quota("user-1") is True

    async def test_budgets_are_per_user(self, limiter: ChatRateLimiterService) -> None:
        await self.exhaust_send(limiter)
        assert await limiter.consume_send_quota("user-1") is False
        assert await limiter.consume_send_quota("user-2") is True

    async def test_clear_resets_a_user(self, limiter: ChatRateLimiterService) -> None:
        await self.exhaust_send(limiter)
        assert await limiter.consume_send_quota("user-1") is False
        limiter.clear_in_memory_quota("user-1")
        assert await limiter.consume_send_quota("user-1") is True

    async def test_allows_again_once_the_window_elapsed(
        self, limiter: ChatRateLimiterService, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        now = [1_000_000]
        monkeypatch.setattr(chat_rate_limiter_service, "_now_ms", lambda: now[0])
        await self.exhaust_send(limiter)
        assert await limiter.consume_send_quota("user-1") is False

        now[0] += 10_001

        assert await limiter.consume_send_quota("user-1") is True


class TestRateLimiterRedis:
    @staticmethod
    def redis(result: int) -> MagicMock:
        client = MagicMock()
        client.eval = AsyncMock(return_value=result)
        return client

    async def test_delegates_to_a_lua_eval_and_a_1_reply_allows(self) -> None:
        redis = self.redis(1)
        limiter = ChatRateLimiterService(redis)

        assert await limiter.consume_send_quota("user-1") is True

        script, num_keys, key, now, window, limit, member = redis.eval.await_args.args
        assert "ZREMRANGEBYSCORE" in script
        assert (num_keys, key, window, limit) == (1, "chat:ratelimit:send:user-1", 10_000, 20)
        assert isinstance(now, int)
        assert isinstance(member, str)

    async def test_a_0_reply_rejects(self) -> None:
        assert await ChatRateLimiterService(self.redis(0)).consume_read_quota("user-1") is False

    async def test_read_quota_uses_its_own_key_and_limit(self) -> None:
        redis = self.redis(1)
        await ChatRateLimiterService(redis).consume_read_quota("user-1")
        _, num_keys, key, _, window, limit, _ = redis.eval.await_args.args
        assert (num_keys, key, window, limit) == (1, "chat:ratelimit:read:user-1", 10_000, 30)

    async def test_never_touches_the_in_memory_store(self) -> None:
        limiter = ChatRateLimiterService(self.redis(1))
        await limiter.consume_send_quota("user-1")
        assert limiter._send_timestamps == {}
        limiter.clear_in_memory_quota("user-1")  # a safe no-op
