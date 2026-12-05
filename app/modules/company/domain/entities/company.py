from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.domain.unset import UNSET
from app.common.utils.time import utcnow
from app.modules.company.domain.exceptions.company_exceptions import (
    CompanyAlreadyDeletedException,
    CompanyOwnershipException,
)
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType


@dataclass(kw_only=True)
class CompanyDetailsUpdate:
    """``Company.update_details`` input: ``UNSET`` leaves a field as it is."""

    name: str | None = UNSET
    logo_url: str | None = UNSET
    description: str | None = UNSET
    website: str | None = UNSET
    size: CompanySize | None = UNSET
    company_type: CompanyType | None = UNSET
    address: str | None = UNSET
    province: str | None = UNSET
    ward: str | None = UNSET


_NULLABLE_FIELDS = (
    "logo_url",
    "description",
    "website",
    "size",
    "company_type",
    "address",
    "province",
    "ward",
)


@dataclass(kw_only=True)
class Company(BaseEntity):
    """Company aggregate root: all company business rules live here. Framework-agnostic."""

    name: str
    slug: str
    owner_id: str
    logo_url: str | None = None
    description: str | None = None
    website: str | None = None
    size: CompanySize | None = None
    company_type: CompanyType | None = None
    address: str | None = None
    province: str | None = None
    ward: str | None = None
    deleted_at: datetime | None = None

    # ─── Business logic ──────────────────────────────────

    def ensure_owner(self, user_id: str) -> None:
        if self.owner_id != user_id:
            raise CompanyOwnershipException()

    def soft_delete(self) -> None:
        if self.deleted_at:
            raise CompanyAlreadyDeletedException()
        self.deleted_at = utcnow()

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def update_details(self, data: CompanyDetailsUpdate) -> None:
        # Truthiness for the name (an empty/null value never blanks it), "was it
        # sent" for the nullable fields, exactly as in the NestJS entity.
        if data.name:
            self.name = data.name
        for name in _NULLABLE_FIELDS:
            value = getattr(data, name)
            if value is not UNSET:
                setattr(self, name, value)
