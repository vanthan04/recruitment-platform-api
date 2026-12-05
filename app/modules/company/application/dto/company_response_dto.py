from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType


class CompanyResponseDto(ResponseModel):
    """Field order is the JSON key order the NestJS API produced."""

    id: str
    name: str
    slug: str
    logo_url: str | None
    description: str | None
    website: str | None
    size: CompanySize | None
    company_type: CompanyType | None
    address: str | None
    province: str | None
    ward: str | None
    owner_id: str
    created_at: datetime
    updated_at: datetime
