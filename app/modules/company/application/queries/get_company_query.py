from __future__ import annotations

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.company.application.dto.company_response_dto import CompanyResponseDto
from app.modules.company.application.mappers.company_response_mapper import (
    CompanyResponseMapper,
)
from app.modules.company.domain.exceptions.company_exceptions import CompanyNotFoundException
from app.modules.company.domain.repositories.company_repository import ICompanyRepository


class GetCompanyQuery(Query[CompanyResponseDto]):
    def __init__(self, company_id: str) -> None:
        self.company_id = company_id


@query_handler(GetCompanyQuery)
class GetCompanyHandler(IQueryHandler[GetCompanyQuery, CompanyResponseDto]):
    def __init__(self, company_repository: ICompanyRepository) -> None:
        self._companies = company_repository

    # No dependency on `job` here: the module arrow only runs jobs -> companies.
    # A client wanting this company's open jobs calls GET /jobs?companyId=...
    async def execute(self, query: GetCompanyQuery) -> CompanyResponseDto:
        company = await self._companies.find_by_id(query.company_id)
        if company is None:
            raise CompanyNotFoundException(query.company_id)
        return CompanyResponseMapper.to_dto(company)
