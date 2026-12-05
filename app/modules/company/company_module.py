from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.company.application.commands.create_company_command import (
    CreateCompanyHandler,
)
from app.modules.company.application.commands.delete_company_command import (
    DeleteCompanyHandler,
)
from app.modules.company.application.commands.update_company_command import (
    UpdateCompanyHandler,
)
from app.modules.company.application.queries.get_company_query import GetCompanyHandler
from app.modules.company.application.queries.list_companies_query import ListCompaniesHandler
from app.modules.company.domain.repositories.company_repository import ICompanyRepository
from app.modules.company.infrastructure.persistence.sqlalchemy.company_sqlalchemy_repository import (  # noqa: E501
    CompanySqlAlchemyRepository,
)
from app.modules.company.infrastructure.repositories.company_infra_repository import (
    CompanyInfraRepository,
)
from app.modules.company.presentation.controllers.company_controller import company_controller


def _providers(container: Container) -> None:
    container.bind(CompanySqlAlchemyRepository)
    # Exported: the job module's CompanyLookupAdapter wraps it.
    container.bind(ICompanyRepository, CompanyInfraRepository)


company_module = Module(
    name="company",
    providers=_providers,
    command_handlers=[CreateCompanyHandler, UpdateCompanyHandler, DeleteCompanyHandler],
    query_handlers=[GetCompanyHandler, ListCompaniesHandler],
    controllers=[company_controller],
)
