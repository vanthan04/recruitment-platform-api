from __future__ import annotations

from app.common.exceptions.domain_exception import UnauthorizedDomainException


def ensure_owner(
    owner_id: str, requester_id: str, message: str | None = None, code: str | None = None
) -> None:
    """Shared "is the requester the owner" check for handlers that only have a
    lookup-port DTO (not the real domain entity) to compare against."""
    if owner_id != requester_id:
        raise UnauthorizedDomainException(message, code)
