from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.company.domain.exceptions.company_exceptions import CompanyNotFoundException
from app.modules.company.domain.repositories.company_repository import ICompanyRepository


class DeleteCompanyCommand(Command[None]):
    def __init__(self, owner_id: str, company_id: str) -> None:
        self.owner_id = owner_id
        self.company_id = company_id


@command_handler(DeleteCompanyCommand)
class DeleteCompanyHandler(ICommandHandler[DeleteCompanyCommand, None]):
    def __init__(self, company_repository: ICompanyRepository) -> None:
        self._companies = company_repository

    async def execute(self, command: DeleteCompanyCommand) -> None:
        company = await self._companies.find_by_id(command.company_id)
        if company is None:
            raise CompanyNotFoundException(command.company_id)

        company.ensure_owner(command.owner_id)
        company.soft_delete()

        await self._companies.update(company)
