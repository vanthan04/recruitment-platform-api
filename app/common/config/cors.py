from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResolvedCorsOptions:
    """``origins=None`` means "reflect any origin" (the dev default)."""

    origins: list[str] | None
    credentials: bool = True


def resolve_cors_options(cors_origin: str | None) -> ResolvedCorsOptions:
    """Shared by the HTTP server and (later) the Socket.IO server. Unset
    CORS_ORIGIN reflects any origin — required in production instead."""
    if not cors_origin:
        return ResolvedCorsOptions(origins=None)
    return ResolvedCorsOptions(origins=[o.strip() for o in cors_origin.split(",")])
