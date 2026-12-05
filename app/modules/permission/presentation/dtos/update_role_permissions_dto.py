from __future__ import annotations

import uuid

from pydantic import field_validator

from app.common.dtos.base_dto import RequestDto


class UpdateRolePermissionsDto(RequestDto):
    """Full replacement set of permission ids granted to the role."""

    permission_ids: list[str]

    @field_validator("permission_ids")
    @classmethod
    def _unique_uuid4s(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("All permissionIds's elements must be unique")
        for item in value:
            try:
                parsed = uuid.UUID(item)
            except (ValueError, AttributeError, TypeError):
                raise ValueError("each value in permissionIds must be a UUID") from None
            if parsed.version != 4:
                raise ValueError("each value in permissionIds must be a UUID")
        return value
