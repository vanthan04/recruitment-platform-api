from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.modules.permission.domain.repositories.role_repository import (
    PermissionRecord,
    RoleRecord,
)


class RoleResponseDto(ResponseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, r: RoleRecord) -> RoleResponseDto:
        return cls(
            id=r.id,
            name=r.name,
            description=r.description,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )


class PermissionResponseDto(ResponseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, p: PermissionRecord) -> PermissionResponseDto:
        return cls(
            id=p.id,
            name=p.name,
            description=p.description,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
