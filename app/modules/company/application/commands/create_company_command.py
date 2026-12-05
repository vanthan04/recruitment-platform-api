from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.database.errors import is_unique_violation, unique_constraint_name
from app.modules.company.application.dto.company_response_dto import CompanyResponseDto
from app.modules.company.application.mappers.company_response_mapper import (
    CompanyResponseMapper,
)
from app.modules.company.domain.entities.company import Company
from app.modules.company.domain.exceptions.company_exceptions import (
    CompanyAlreadyExistsException,
    CompanySlugTakenException,
    InvalidLogoUrlException,
)
from app.modules.company.domain.repositories.company_repository import ICompanyRepository
from app.modules.company.domain.value_objects.company_size import CompanySize
from app.modules.company.domain.value_objects.company_type import CompanyType
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider

SLUG_UNIQUE_CONSTRAINT = "companies_slug_key"


@dataclass(kw_only=True)
class CreateCompanyInput:
    name: str
    logo_url: str | None = None
    description: str | None = None
    website: str | None = None
    size: CompanySize | None = None
    company_type: CompanyType | None = None
    address: str | None = None
    province: str | None = None
    ward: str | None = None


class CreateCompanyCommand(Command[CompanyResponseDto]):
    def __init__(self, owner_id: str, input: CreateCompanyInput) -> None:
        self.owner_id = owner_id
        self.input = input


def slug_base(name: str) -> str:
    """lower -> NFD -> strip combining marks (U+0300-U+036F) -> non [a-z0-9] runs
    to "-" -> trim dashes: the same steps as the NestJS ``generateUniqueSlug``."""
    text = unicodedata.normalize("NFD", name.lower())
    text = re.sub("[̀-ͯ]", "", text)
    text = re.sub("[^a-z0-9]+", "-", text)
    return re.sub("^-+|-+$", "", text)


@command_handler(CreateCompanyCommand)
class CreateCompanyHandler(ICommandHandler[CreateCompanyCommand, CompanyResponseDto]):
    def __init__(
        self, company_repository: ICompanyRepository, file_storage: IFileStorageProvider
    ) -> None:
        self._companies = company_repository
        self._storage = file_storage

    async def execute(self, command: CreateCompanyCommand) -> CompanyResponseDto:
        input = command.input
        if await self._companies.find_by_owner_id(command.owner_id) is not None:
            raise CompanyAlreadyExistsException()

        if input.logo_url and not self._storage.is_owned_url(input.logo_url):
            raise InvalidLogoUrlException()

        company = Company(
            name=input.name,
            slug=await self._generate_unique_slug(input.name),
            logo_url=input.logo_url,
            description=input.description,
            website=input.website,
            size=input.size,
            company_type=input.company_type,
            address=input.address,
            province=input.province,
            ward=input.ward,
            owner_id=command.owner_id,
        )

        # The owner and slug checks above are check-then-insert, not atomic: two
        # near-simultaneous requests can both pass. The table has two unique
        # constraints (slug, and ownerId for active companies only), so which one
        # fired must be told apart: a slug race is not "you already own a company".
        try:
            saved = await self._companies.save_with_owner_link(company)
        except Exception as error:
            if is_unique_violation(error):
                if unique_constraint_name(error) == SLUG_UNIQUE_CONSTRAINT:  # type: ignore[arg-type]
                    raise CompanySlugTakenException() from None
                raise CompanyAlreadyExistsException() from None
            raise

        return CompanyResponseMapper.to_dto(saved)

    async def _generate_unique_slug(self, name: str) -> str:
        base = slug_base(name)
        slug, suffix = base, 1
        while await self._companies.exists_by_slug(slug):
            suffix += 1
            slug = f"{base}-{suffix}"
        return slug
