from __future__ import annotations

from fastapi import Response

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import Inject
from app.modules.category.application.commands.create_category_command import (
    CreateCategoryCommand,
)
from app.modules.category.application.commands.delete_category_command import (
    DeleteCategoryCommand,
)
from app.modules.category.application.commands.update_category_command import (
    UpdateCategoryCommand,
)
from app.modules.category.application.queries.list_categories_query import ListCategoriesQuery
from app.modules.category.presentation.dtos.category_dtos import (
    CreateCategoryDto,
    UpdateCategoryDto,
)

category_controller = Controller("/categories", tags=["categories"])
controller = category_controller


@controller.post(
    "", permissions=[Permission.CATEGORY_CREATE], summary="Create a job category (Admin only)"
)
async def create(dto: CreateCategoryDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CreateCategoryCommand(dto.name))
    return ApiResponse.ok(result, "Category created successfully")


@controller.get("", public=True, summary="List all job categories (public)")
async def list_categories(query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(ListCategoriesQuery())
    return ApiResponse.ok(result, "Categories retrieved successfully")


@controller.patch(
    "/{id}", permissions=[Permission.CATEGORY_UPDATE], summary="Update a job category (Admin only)"
)
async def update(id: str, dto: UpdateCategoryDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(UpdateCategoryCommand(id, dto.name))
    return ApiResponse.ok(result, "Category updated successfully")


@controller.delete(
    "/{id}",
    permissions=[Permission.CATEGORY_DELETE],
    status_code=204,
    summary="Delete a job category (Admin only)",
)
async def delete(id: str, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteCategoryCommand(id))
    return Response(status_code=204)
