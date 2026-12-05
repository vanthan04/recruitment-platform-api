from __future__ import annotations

from app.modules.company.application.dto.company_response_dto import CompanyResponseDto
from app.modules.company.domain.entities.company import Company


class CompanyResponseMapper:
    @staticmethod
    def to_dto(company: Company) -> CompanyResponseDto:
        return CompanyResponseDto(
            id=company.id,
            name=company.name,
            slug=company.slug,
            logo_url=company.logo_url,
            description=company.description,
            website=company.website,
            size=company.size,
            company_type=company.company_type,
            address=company.address,
            province=company.province,
            ward=company.ward,
            owner_id=company.owner_id,
            created_at=company.created_at,
            updated_at=company.updated_at,
        )

    @staticmethod
    def to_dto_list(companies: list[Company]) -> list[CompanyResponseDto]:
        return [CompanyResponseMapper.to_dto(c) for c in companies]
