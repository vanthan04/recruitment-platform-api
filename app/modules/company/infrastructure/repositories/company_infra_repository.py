from __future__ import annotations

from sqlalchemy import ColumnElement

from app.common.database.models import CompanyModel
from app.common.utils.pagination import normalize_pagination
from app.modules.company.domain.entities.company import Company
from app.modules.company.domain.repositories.company_repository import (
    ICompanyRepository,
    PaginatedCompanies,
)
from app.modules.company.infrastructure.persistence.mappers.company_mapper import CompanyMapper
from app.modules.company.infrastructure.persistence.sqlalchemy.company_sqlalchemy_repository import (  # noqa: E501
    CompanySqlAlchemyRepository,
)


def _maybe(raw: CompanyModel | None) -> Company | None:
    return CompanyMapper.to_domain(raw) if raw is not None else None


class CompanyInfraRepository(ICompanyRepository):
    def __init__(self, company_sqlalchemy: CompanySqlAlchemyRepository) -> None:
        self._rows = company_sqlalchemy

    async def find_by_id(self, id: str) -> Company | None:
        return _maybe(await self._rows.find_by_id(id))

    async def find_by_slug(self, slug: str) -> Company | None:
        return _maybe(await self._rows.find_by_slug(slug))

    async def find_by_owner_id(self, owner_id: str) -> Company | None:
        return _maybe(await self._rows.find_by_owner_id(owner_id))

    async def find_many_by_ids(self, ids: list[str]) -> list[Company]:
        if not ids:
            return []
        return [CompanyMapper.to_domain(r) for r in await self._rows.find_many_by_ids(ids)]

    async def exists_by_slug(self, slug: str) -> bool:
        return await self._rows.exists_by_slug(slug)

    async def find_all_paginated(
        self, page: int, limit: int, keyword: str | None = None
    ) -> PaginatedCompanies:
        p = normalize_pagination(page, limit)
        conditions: list[ColumnElement[bool]] = [CompanyModel.deleted_at.is_(None)]
        if keyword:
            # Prisma `contains` + `mode: insensitive`: ILIKE with % and _ escaped.
            conditions.append(CompanyModel.name.icontains(keyword, autoescape=True))
        rows, total = await self._rows.find_all_paginated(p.skip, p.limit, conditions)
        return PaginatedCompanies(companies=[CompanyMapper.to_domain(r) for r in rows], total=total)

    async def save(self, company: Company) -> Company:
        return CompanyMapper.to_domain(
            await self._rows.create(CompanyMapper.to_persistence(company))
        )

    async def save_with_owner_link(self, company: Company) -> Company:
        raw = await self._rows.create_with_owner_link(
            CompanyMapper.to_persistence(company), company.owner_id
        )
        return CompanyMapper.to_domain(raw)

    async def update(self, company: Company) -> Company:
        raw = await self._rows.update(company.id, CompanyMapper.to_persistence(company))
        return CompanyMapper.to_domain(raw)

    async def delete(self, id: str) -> None:
        await self._rows.delete(id)
