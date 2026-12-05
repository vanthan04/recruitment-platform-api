from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
)


class UserNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("User", id, "USER_NOT_FOUND")


class CannotModifyOwnAccountException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Admins cannot change their own status or role — ask another admin to do it",
            "USER_CANNOT_MODIFY_OWN_ACCOUNT",
        )


class CannotRemoveLastAdminException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Cannot block or demote the last active admin account",
            "USER_CANNOT_REMOVE_LAST_ADMIN",
        )


class InvalidAvatarUrlException(BusinessRuleViolationException):
    """avatarUrl must be a URL this app's own storage issued (POST /files/upload),
    not an arbitrary external URL (tracking pixel / hotlink)."""

    def __init__(self) -> None:
        super().__init__(
            "avatarUrl must point to a file uploaded through this app",
            "USER_INVALID_AVATAR_URL",
        )
