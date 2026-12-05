from __future__ import annotations

from abc import ABC, abstractmethod


class ISessionRevocationPort(ABC):
    """Lets the user module end a user's sessions without depending on the auth
    module (which itself depends on user — the reverse would be circular)."""

    @abstractmethod
    async def revoke_all_for_user(self, user_id: str) -> None: ...
