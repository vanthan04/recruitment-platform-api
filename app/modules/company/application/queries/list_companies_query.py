from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.company.application.dto.company_response_dto import CompanyResponseDto
from app.modules.company.application.mappers.company_response_mapper import (
    CompanyResponseMapper,
)
from app.modules.company.domain.repositories.company_repository import ICompanyRepository


@dataclass(frozen=True)
class ListCompaniesInput:
    page: int
    limit: int
    keyword: str | None = None


@dataclass
class ListCompaniesResult:
    companies: list[CompanyResponseDto]
    total: int
    page: int
    limit: int


class ListCompaniesQuery(Query[ListCompaniesResult]):
    def __init__(self, input: ListCompaniesInput) -> None:
        self.input = input


@query_handler(ListCompaniesQuery)
class ListCompaniesHandler(IQueryHandler[ListCompaniesQuery, ListCompaniesResult]):
    def __init__(self, company_repository: ICompanyRepository) -> None:
        self._companies = company_repository

    async def execute(self, query: ListCompaniesQuery) -> ListCompaniesResult:
        input = query.input
        result = await self._companies.find_all_paginated(input.page, input.limit, input.keyword)
        return ListCompaniesResult(
            companies=CompanyResponseMapper.to_dto_list(result.companies),
            total=result.total,
            page=input.page,
            limit=input.limit,
        )
