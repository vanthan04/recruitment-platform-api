from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthenticatedUser:
    """``request.state.user`` once the JWT guard has run (``req.user`` in NestJS)."""

    id: str
    email: str
    role: str
