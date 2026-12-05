from __future__ import annotations

from abc import ABC, abstractmethod


class ILoginAttemptTrackerPort(ABC):
    """Per-identifier (login email) failed-login tracking that locks an account
    after repeated wrong passwords — independent of the per-IP throttler, which
    a distributed or low-and-slow attacker can stay under. Keyed by the raw
    email so behavior is identical whether or not the account exists."""

    @abstractmethod
    async def is_locked(self, identifier: str) -> bool: ...

    @abstractmethod
    async def register_failure(self, identifier: str) -> None: ...

    @abstractmethod
    async def reset_on_success(self, identifier: str) -> None: ...
