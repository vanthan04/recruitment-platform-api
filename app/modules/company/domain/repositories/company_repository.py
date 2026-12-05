from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.modules.company.domain.entities.company import Company


@dataclass
class PaginatedCompanies:
    companies: list[Company] = field(default_factory=list)
    total: int = 0


class ICompanyRepository(ABC):
    """Company repository port; the implementation lives in infrastructure.
    Exported for other modules' adapters (the job module's CompanyLookupAdapter)."""

    @abstractmethod
    async def find_by_id(self, id: str) -> Company | None: ...

    @abstractmethod
    async def find_many_by_ids(self, ids: list[str]) -> list[Company]: ...

    @abstractmethod
    async def find_by_slug(self, slug: str) -> Company | None: ...

    @abstractmethod
    async def find_by_owner_id(self, owner_id: str) -> Company | None: ...

    @abstractmethod
    async def exists_by_slug(self, slug: str) -> bool: ...

    @abstractmethod
    async def find_all_paginated(
        self, page: int, limit: int, keyword: str | None = None
    ) -> PaginatedCompanies: ...

    @abstractmethod
    async def save(self, company: Company) -> Company: ...

    @abstractmethod
    async def save_with_owner_link(self, company: Company) -> Company:
        """Atomically creates the company and links it to ``company.owner_id``'s user row."""

    @abstractmethod
    async def update(self, company: Company) -> Company: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...
