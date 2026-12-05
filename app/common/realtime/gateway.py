"""``Gateway`` — the counterpart of a NestJS ``@WebSocketGateway`` class.

    class ChatGateway(Gateway):
        namespace_path = "/ws"

        @subscribe("message:send")
        async def on_message_send(self, sid, data): ...

``@subscribe(event)`` is ``@SubscribeMessage(event)`` (event names like
``message:send`` can't be python-socketio's ``on_<event>`` method names).
``on_connect``/``on_disconnect`` are the connection hooks. Modules list their
gateways in ``Module(gateways=[...])``; the app registers them on the shared
server at startup, once the container's overrides are in place.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import socketio

_EVENT_ATTR = "__ws_event__"


def subscribe(event: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, _EVENT_ATTR, event)
        return fn

    return decorate


class Gateway(socketio.AsyncNamespace):
    namespace_path: str = "/"

    def __init__(self) -> None:
        super().__init__(self.namespace_path)
        self._handlers: dict[str, Callable[..., Any]] = {}
        for name in dir(type(self)):
            event = getattr(getattr(type(self), name, None), _EVENT_ATTR, None)
            if event is not None:
                self._handlers[event] = getattr(self, name)

    async def trigger_event(self, event: str, *args: Any) -> Any:
        handler = self._handlers.get(event)
        if handler is None:
            return await super().trigger_event(event, *args)
        sid, *rest = args
        # Socket.IO allows an event with no payload; the handler always gets one.
        return await handler(sid, rest[0] if rest else None)

    async def disconnect_room(self, room: str) -> None:
        """``server.in(room).disconnectSockets(true)``."""
        participants = [
            sid for sid, _ in self.server.manager.get_participants(self.namespace, room)
        ]
        for sid in participants:
            await self.server.disconnect(sid, namespace=self.namespace)
