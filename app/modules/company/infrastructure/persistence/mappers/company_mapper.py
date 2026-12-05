from __future__ import annotations

from typing import Any

from app.common.database.models import CompanyModel
from app.modules.company.domain.entities.company import Company
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType


class CompanyMapper:
    @staticmethod
    def to_domain(raw: CompanyModel) -> Company:
        return Company(
            id=raw.id,
            name=raw.name,
            slug=raw.slug,
            logo_url=raw.logo_url,
            description=raw.description,
            website=raw.website,
            size=CompanySize(raw.size) if raw.size else None,
            company_type=CompanyType(raw.company_type) if raw.company_type else None,
            address=raw.address,
            province=raw.province,
            ward=raw.ward,
            owner_id=raw.owner_id,
            created_at=raw.created_at,
            updated_at=raw.updated_at,
            deleted_at=raw.deleted_at,
        )

    @staticmethod
    def to_persistence(company: Company) -> dict[str, Any]:
        return {
            "name": company.name,
            "slug": company.slug,
            "logo_url": company.logo_url,
            "description": company.description,
            "website": company.website,
            "size": company.size.value if company.size else None,
            "company_type": company.company_type.value if company.company_type else None,
            "address": company.address,
            "province": company.province,
            "ward": company.ward,
            "owner_id": company.owner_id,
            "deleted_at": company.deleted_at,
        }
