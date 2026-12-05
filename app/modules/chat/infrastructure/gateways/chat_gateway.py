"""Chat over Socket.IO, namespace ``/ws`` — port of chat.gateway.ts.

Client -> server: ``conversation:subscribe``/``unsubscribe``, ``message:send``,
``message:read``, ``typing:start``/``stop``. Server -> client:
``message:new``/``updated``/``deleted`` (driven by the domain events, so a
message created over REST is broadcast identically), ``message:ack``,
``message:error``, ``message:read``, ``user:online``/``offline``, ``error``.
"""

from __future__ import annotations

import logging
from typing import Any

from app.common.config.settings import Settings
from app.common.cqrs.bus import CommandBus
from app.common.dtos.api_response import to_jsonable
from app.common.events.event_bus import EventBus
from app.common.realtime.gateway import Gateway, subscribe
from app.common.security.jwt_service import JwtService
from app.common.utils.time import to_iso_z, utcnow
from app.modules.chat.application.commands.create_message_command import CreateMessageCommand
from app.modules.chat.application.commands.mark_conversation_read_command import (
    MarkConversationReadCommand,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_deleted_event import (
    MESSAGE_DELETED_EVENT,
    MessageDeletedEvent,
)
from app.modules.chat.infrastructure.events.message_sent_event import (
    MESSAGE_SENT_EVENT,
    MessageSentEvent,
)
from app.modules.chat.infrastructure.events.message_updated_event import (
    MESSAGE_UPDATED_EVENT,
    MessageUpdatedEvent,
)
from app.modules.chat.infrastructure.gateways.ws_auth import authenticate_socket
from app.modules.chat.infrastructure.gateways.ws_validate import (
    get_safe_error_message,
    validate_ws_payload,
)
from app.modules.chat.infrastructure.services.chat_presence_service import ChatPresenceService
from app.modules.chat.infrastructure.services.chat_rate_limiter_service import (
    ChatRateLimiterService,
)
from app.modules.chat.presentation.dtos.chat_dtos import ConversationIdWsDto, SendMessageWsDto
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)

logger = logging.getLogger("ChatGateway")


def user_room(user_id: str) -> str:
    return f"user:{user_id}"


def conversation_room(conversation_id: str) -> str:
    return f"conversation:{conversation_id}"


class ChatGateway(Gateway):
    namespace_path = "/ws"

    def __init__(
        self,
        settings: Settings,
        jwt_service: JwtService,
        command_bus: CommandBus,
        conversation_repository: IConversationRepository,
        presence_service: ChatPresenceService,
        rate_limiter: ChatRateLimiterService,
    ) -> None:
        super().__init__()
        self._settings = settings
        self._jwt = jwt_service
        self._commands = command_bus
        self._conversations = conversation_repository
        self._presence = presence_service
        self._rate_limiter = rate_limiter

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(USER_SESSION_REVOKED_EVENT, self.handle_session_revoked)
        event_bus.on(MESSAGE_SENT_EVENT, self.handle_message_sent)
        event_bus.on(MESSAGE_UPDATED_EVENT, self.handle_message_updated)
        event_bus.on(MESSAGE_DELETED_EVENT, self.handle_message_deleted)

    async def _user_id(self, sid: str) -> str | None:
        session = await self.get_session(sid)
        return session.get("userId")

    # ─── Connection lifecycle ────────────────────────────────

    async def on_connect(self, sid: str, environ: dict[str, Any], auth: Any = None) -> bool:
        try:
            user = authenticate_socket(
                self._jwt, self._settings.jwt_secret, environ.get("HTTP_COOKIE")
            )
            await self.save_session(sid, {"userId": user.id, "role": user.role})
            await self.enter_room(sid, user_room(user.id))

            if self._presence.add_socket(user.id, sid):
                await self._broadcast_presence(user.id, "user:online")
        except Exception as error:
            logger.debug("WS handshake rejected: %s", error)
            await self.emit("error", {"message": "Unauthorized"}, to=sid)
            return False  # the server then disconnects the socket
        return True

    async def on_disconnect(self, sid: str, reason: Any = None) -> None:
        user_id = await self._user_id(sid)
        if not user_id:
            return
        # The in-memory quota is keyed by user, so it is only cleared once every
        # socket of the user is gone (a reconnect can't reset it); after that,
        # keeping it would only grow memory.
        if self._presence.remove_socket(user_id, sid):
            self._rate_limiter.clear_in_memory_quota(user_id)
            await self._broadcast_presence(user_id, "user:offline")

    async def handle_session_revoked(self, event: UserSessionRevokedEvent) -> None:
        """Logout, logout-all or an admin block: a standing socket never makes a
        REST call that would re-check anything, so this is what ends it."""
        await self.disconnect_room(user_room(event.user_id))

    # ─── Client events ───────────────────────────────────────

    @subscribe("conversation:subscribe")
    async def on_subscribe(self, sid: str, raw: Any) -> None:
        user_id = await self._user_id(sid)
        if not await self._rate_limiter.consume_read_quota(user_id):  # type: ignore[arg-type]
            await self.emit("error", {"message": "Too many requests — slow down"}, to=sid)
            return
        try:
            data = validate_ws_payload(ConversationIdWsDto, raw)
            conversation = await self._conversations.find_by_id(data.conversation_id)
            if conversation is None or not conversation.is_member(user_id):  # type: ignore[arg-type]
                await self.emit("error", {"message": "Not a member of this conversation"}, to=sid)
                return
            await self.enter_room(sid, conversation_room(data.conversation_id))
        except Exception as error:
            await self.emit("error", {"message": get_safe_error_message(error)}, to=sid)

    @subscribe("conversation:unsubscribe")
    async def on_unsubscribe(self, sid: str, raw: Any) -> None:
        try:
            data = validate_ws_payload(ConversationIdWsDto, raw)
            await self.leave_room(sid, conversation_room(data.conversation_id))
        except Exception as error:
            await self.emit("error", {"message": get_safe_error_message(error)}, to=sid)

    @subscribe("message:send")
    async def on_message_send(self, sid: str, raw: Any) -> None:
        user_id = await self._user_id(sid)

        if not await self._rate_limiter.consume_send_quota(user_id):  # type: ignore[arg-type]
            client_message_id = raw.get("clientMessageId") if isinstance(raw, dict) else None
            await self.emit(
                "message:error",
                _without_none(
                    {
                        "clientMessageId": client_message_id,
                        "message": "Too many messages — slow down",
                    }
                ),
                to=sid,
            )
            return

        data: SendMessageWsDto | None = None
        try:
            data = validate_ws_payload(SendMessageWsDto, raw)
            # Broadcasting happens in handle_message_sent (from the MESSAGE_SENT
            # event the command emits), not here — a message created over REST
            # broadcasts identically. This handler only owns the ack.
            message = await self._commands.execute(
                CreateMessageCommand(
                    user_id,  # type: ignore[arg-type]
                    data.conversation_id,
                    data.client_message_id,
                    data.content,
                    data.message_type or MessageType.TEXT,
                    data.attachment_inputs(),
                )
            )
            await self.emit(
                "message:ack",
                to_jsonable({"clientMessageId": data.client_message_id, "message": message}),
                to=sid,
            )
        except Exception as error:
            await self.emit(
                "message:error",
                _without_none(
                    {
                        "clientMessageId": data.client_message_id if data else None,
                        "message": get_safe_error_message(error),
                    }
                ),
                to=sid,
            )

    @subscribe("message:read")
    async def on_message_read(self, sid: str, raw: Any) -> None:
        user_id = await self._user_id(sid)
        if not await self._rate_limiter.consume_read_quota(user_id):  # type: ignore[arg-type]
            await self.emit("error", {"message": "Too many requests — slow down"}, to=sid)
            return
        try:
            data = validate_ws_payload(ConversationIdWsDto, raw)
            await self._commands.execute(
                MarkConversationReadCommand(user_id, data.conversation_id)  # type: ignore[arg-type]
            )
            await self.emit(
                "message:read",
                {
                    "conversationId": data.conversation_id,
                    "userId": user_id,
                    "readAt": to_iso_z(utcnow()),
                },
                room=conversation_room(data.conversation_id),
            )
        except Exception as error:
            await self.emit("error", {"message": get_safe_error_message(error)}, to=sid)

    @subscribe("typing:start")
    async def on_typing_start(self, sid: str, raw: Any) -> None:
        await self._broadcast_typing(sid, raw, "typing:start")

    @subscribe("typing:stop")
    async def on_typing_stop(self, sid: str, raw: Any) -> None:
        await self._broadcast_typing(sid, raw, "typing:stop")

    # ─── Domain events -> broadcasts ─────────────────────────

    def _audience(self, conversation_id: str, sender_id: str, recipient_id: str) -> list[str]:
        """The conversation room (whoever has it open) plus both participants'
        personal rooms (their conversation list, every tab/device). Socket.IO
        delivers once per socket even if it is in several of these rooms."""
        return [conversation_room(conversation_id), user_room(sender_id), user_room(recipient_id)]

    async def handle_message_sent(self, event: MessageSentEvent) -> None:
        await self.emit(
            "message:new",
            to_jsonable(event.message),
            to=self._audience(event.conversation_id, event.sender_id, event.recipient_id),
        )

    async def handle_message_updated(self, event: MessageUpdatedEvent) -> None:
        await self.emit(
            "message:updated",
            to_jsonable(event.message),
            to=self._audience(event.conversation_id, event.sender_id, event.recipient_id),
        )

    async def handle_message_deleted(self, event: MessageDeletedEvent) -> None:
        await self.emit(
            "message:deleted",
            to_jsonable(event.message),
            to=self._audience(event.conversation_id, event.sender_id, event.recipient_id),
        )

    # ─── Helpers ─────────────────────────────────────────────

    async def _broadcast_typing(self, sid: str, raw: Any, event: str) -> None:
        user_id = await self._user_id(sid)
        # Unlike send/read, a bad typing event isn't worth reporting back: drop it.
        try:
            data = validate_ws_payload(ConversationIdWsDto, raw)
            conversation = await self._conversations.find_by_id(data.conversation_id)
            if conversation is None or not conversation.is_member(user_id):  # type: ignore[arg-type]
                return
            await self.emit(
                event,
                {"conversationId": data.conversation_id, "userId": user_id},
                room=conversation_room(data.conversation_id),
                skip_sid=sid,
            )
        except Exception:
            pass

    async def _broadcast_presence(self, user_id: str, event: str) -> None:
        page = await self._conversations.find_many_for_user(user_id, 1, 100)
        for row in page.items:
            await self.emit(
                event,
                {"userId": user_id},
                room=user_room(row.conversation.other_participant_id(user_id)),
            )


def _without_none(payload: dict[str, Any]) -> dict[str, Any]:
    """``undefined`` properties are dropped by JSON.stringify on the Nest side."""
    return {k: v for k, v in payload.items() if v is not None}
