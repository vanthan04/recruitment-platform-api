"""API entrypoint.

    uvicorn --factory app.main_api:create_app --host 0.0.0.0 --port 8080

One worker per container: cron jobs run in-process, and several workers would
each run them (the same single-process assumption as the NestJS API). The
Socket.IO gateways (chat presence, rooms) rely on it too.
"""

from __future__ import annotations

import socketio

from app.bootstrap import create_api_app, with_realtime


def create_app() -> socketio.ASGIApp:
    return with_realtime(create_api_app())
