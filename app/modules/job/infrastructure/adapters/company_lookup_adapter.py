from __future__ import annotations

from app.modules.company.domain.repositories.company_repository import ICompanyRepository
from app.modules.job.application.ports.company_lookup_port import (
    ICompanyLookupPort,
    JobCompanySummary,
)

KEYWORD_SEARCH_LIMIT = 100


class CompanyLookupAdapter(ICompanyLookupPort):
    def __init__(self, company_repository: ICompanyRepository) -> None:
        self._companies = company_repository

    async def find_many_by_ids(self, ids: list[str]) -> dict[str, JobCompanySummary]:
        companies = await self._companies.find_many_by_ids(list(dict.fromkeys(ids)))
        return {
            c.id: JobCompanySummary(id=c.id, name=c.name, logo_url=c.logo_url) for c in companies
        }

    async def search_ids_by_keyword(self, keyword: str) -> list[str]:
        result = await self._companies.find_all_paginated(1, KEYWORD_SEARCH_LIMIT, keyword)
        return [c.id for c in result.companies]
