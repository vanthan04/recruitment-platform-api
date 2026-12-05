from __future__ import annotations

from typing import Annotated

from fastapi import Query, Response

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.company.application.commands.create_company_command import (
    CreateCompanyCommand,
)
from app.modules.company.application.commands.delete_company_command import (
    DeleteCompanyCommand,
)
from app.modules.company.application.commands.update_company_command import (
    UpdateCompanyCommand,
)
from app.modules.company.application.queries.get_company_query import GetCompanyQuery
from app.modules.company.application.queries.list_companies_query import (
    ListCompaniesInput,
    ListCompaniesQuery,
)
from app.modules.company.presentation.dtos.company_dtos import (
    CreateCompanyDto,
    SearchCompanyDto,
    UpdateCompanyDto,
)

company_controller = Controller("/companies", tags=["companies"])
controller = company_controller


@controller.post(
    "",
    permissions=[Permission.COMPANY_CREATE],
    summary="Create my company (Recruiter only, 1 per recruiter)",
)
async def create(
    me: CurrentUser, dto: CreateCompanyDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(CreateCompanyCommand(me.id, dto.to_input()))
    return ApiResponse.ok(result, "Company created successfully")


@controller.get("", public=True, summary="List and search companies")
async def list_companies(
    query: Annotated[SearchCompanyDto, Query()], query_bus: QueryBus = Inject(QueryBus)
):
    result = await query_bus.execute(
        ListCompaniesQuery(
            ListCompaniesInput(page=query.page, limit=query.limit, keyword=query.keyword)
        )
    )
    return ApiResponse.ok(
        result.companies,
        "Companies retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


@controller.get("/{id}", public=True, summary="Get company by ID")
async def get_by_id(id: str, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetCompanyQuery(id))
    return ApiResponse.ok(result, "Company retrieved successfully")


@controller.patch(
    "/{id}", permissions=[Permission.COMPANY_UPDATE], summary="Update company (Owner only)"
)
async def update(
    id: str, me: CurrentUser, dto: UpdateCompanyDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(UpdateCompanyCommand(me.id, id, dto.to_input()))
    return ApiResponse.ok(result, "Company updated successfully")


@controller.delete(
    "/{id}",
    permissions=[Permission.COMPANY_DELETE],
    status_code=204,
    summary="Delete company (Owner only, soft delete)",
)
async def delete(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteCompanyCommand(me.id, id))
    return Response(status_code=204)
