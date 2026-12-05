"""The Socket.IO server shared by every realtime gateway — the counterpart of
NestJS's IoAdapter (common/adapters/socket-io.adapter.ts).

One server, one namespace per gateway (``/ws`` chat, later ``/rtc`` and
``/monitor``), served at the default ``/socket.io/`` path next to the REST API
(see ``with_realtime`` in bootstrap). CORS follows the same CORS_ORIGIN rule as
the HTTP server.
"""

from __future__ import annotations

import socketio

from app.common.config.cors import resolve_cors_options
from app.common.config.settings import Settings


def create_socket_server(settings: Settings) -> socketio.AsyncServer:
    cors = resolve_cors_options(settings.cors_origin)
    return socketio.AsyncServer(
        async_mode="asgi",
        # Unset CORS_ORIGIN reflects any origin (dev only; production requires it).
        cors_allowed_origins=cors.origins or "*",
        cors_credentials=cors.credentials,
        # Socket.IO (node) accepts the connection before the gateway's connect
        # handler runs; a rejected handshake then gets an `error` event and a
        # disconnect, not a connect_error. Clients rely on that sequence.
        always_connect=True,
        logger=False,
        engineio_logger=False,
    )
