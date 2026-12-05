from __future__ import annotations

from dataclasses import dataclass

USER_SESSION_REVOKED_EVENT = "user.session_revoked"


@dataclass(frozen=True)
class UserSessionRevokedEvent:
    """Fired whenever a user's sessions are forcibly ended (logout, logout-all,
    password change/reset, admin block or role change) so anything holding a
    long-lived connection for that user (chat/realtime sockets) can drop it."""

    user_id: str
