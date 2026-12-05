from __future__ import annotations


class ChatPresenceService:
    """In-memory, single-instance presence (user id -> connected socket ids).

    Enough for the single-process deployment; across several instances this
    state (and Socket.IO's room broadcasting) would need a shared store.
    """

    def __init__(self) -> None:
        self._sockets_by_user: dict[str, set[str]] = {}

    def add_socket(self, user_id: str, socket_id: str) -> bool:
        """True if this socket just brought the user online."""
        sockets = self._sockets_by_user.setdefault(user_id, set())
        was_offline = not sockets
        sockets.add(socket_id)
        return was_offline

    def remove_socket(self, user_id: str, socket_id: str) -> bool:
        """True if this was the user's last socket (they just went offline)."""
        sockets = self._sockets_by_user.get(user_id)
        if sockets is None:
            return False
        sockets.discard(socket_id)
        if not sockets:
            del self._sockets_by_user[user_id]
            return True
        return False

    def is_online(self, user_id: str) -> bool:
        return bool(self._sockets_by_user.get(user_id))
