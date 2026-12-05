from __future__ import annotations

from app.common.exceptions.domain_exception import (
    BusinessRuleViolationException,
    EntityNotFoundException,
)


class RoleNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Role", id, "ROLE_NOT_FOUND")


class PermissionNotFoundException(EntityNotFoundException):
    def __init__(self, id: str | None = None) -> None:
        super().__init__("Permission", id, "PERMISSION_NOT_FOUND")


class CannotRemoveLastRbacAdminPermissionException(BusinessRuleViolationException):
    def __init__(self) -> None:
        super().__init__(
            "Cannot remove role:permission:manage — no role would be left able to administer RBAC",
            "CANNOT_REMOVE_LAST_RBAC_ADMIN_PERMISSION",
        )
