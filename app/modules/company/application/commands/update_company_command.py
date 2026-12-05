from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.company.application.dto.company_response_dto import CompanyResponseDto
from app.modules.company.application.mappers.company_response_mapper import (
    CompanyResponseMapper,
)
from app.modules.company.domain.entities.company import CompanyDetailsUpdate
from app.modules.company.domain.exceptions.company_exceptions import (
    CompanyNotFoundException,
    InvalidLogoUrlException,
)
from app.modules.company.domain.repositories.company_repository import ICompanyRepository
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider


@dataclass(kw_only=True)
class UpdateCompanyInput(CompanyDetailsUpdate):
    """Only the fields the client sent are set; everything else is ``UNSET``."""


class UpdateCompanyCommand(Command[CompanyResponseDto]):
    def __init__(self, owner_id: str, company_id: str, input: UpdateCompanyInput) -> None:
        self.owner_id = owner_id
        self.company_id = company_id
        self.input = input


@command_handler(UpdateCompanyCommand)
class UpdateCompanyHandler(ICommandHandler[UpdateCompanyCommand, CompanyResponseDto]):
    def __init__(
        self, company_repository: ICompanyRepository, file_storage: IFileStorageProvider
    ) -> None:
        self._companies = company_repository
        self._storage = file_storage

    async def execute(self, command: UpdateCompanyCommand) -> CompanyResponseDto:
        company = await self._companies.find_by_id(command.company_id)
        if company is None:
            raise CompanyNotFoundException(command.company_id)

        company.ensure_owner(command.owner_id)

        logo_url = command.input.logo_url
        if logo_url and not self._storage.is_owned_url(logo_url):
            raise InvalidLogoUrlException()

        company.update_details(command.input)

        updated = await self._companies.update(company)
        return CompanyResponseMapper.to_dto(updated)
