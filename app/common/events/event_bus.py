"""In-process event emitter — the counterpart of ``@nestjs/event-emitter``.

Used for the same purpose: e.g. ``user.session_revoked`` lets the realtime
gateways drop a user's sockets without the auth module depending on them.
Listeners run after ``emit`` returns (like EventEmitter2's async listeners)
and a failing listener is logged, never raised into the emitter's request.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Listener = Callable[[Any], Any]


class EventBus:
    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = defaultdict(list)
        self._pending: set[asyncio.Task[Any]] = set()

    def on(self, event: str, listener: Listener) -> None:
        self._listeners[event].append(listener)

    def emit(self, event: str, payload: Any) -> None:
        for listener in list(self._listeners.get(event, [])):
            try:
                result = listener(payload)
            except Exception:
                logger.exception("Listener for %s failed", event)
                continue
            if inspect.isawaitable(result):
                task = asyncio.ensure_future(result)
                self._pending.add(task)
                task.add_done_callback(self._on_done(event))

    def _on_done(self, event: str):
        def callback(task: asyncio.Task[Any]) -> None:
            self._pending.discard(task)
            if not task.cancelled() and task.exception() is not None:
                logger.error("Listener for %s failed", event, exc_info=task.exception())

        return callback
