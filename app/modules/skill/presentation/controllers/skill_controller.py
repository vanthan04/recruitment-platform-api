from __future__ import annotations

from fastapi import Response

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import Inject
from app.modules.skill.application.commands.create_skill_command import (
    CreateSkillCommand,
)
from app.modules.skill.application.commands.delete_skill_command import (
    DeleteSkillCommand,
)
from app.modules.skill.application.commands.update_skill_command import (
    UpdateSkillCommand,
)
from app.modules.skill.application.queries.list_skills_query import ListSkillsQuery
from app.modules.skill.presentation.dtos.skill_dtos import (
    CreateSkillDto,
    UpdateSkillDto,
)

skill_controller = Controller("/skills", tags=["skills"])
controller = skill_controller


@controller.post("", permissions=[Permission.SKILL_CREATE], summary="Create a skill (Admin only)")
async def create(dto: CreateSkillDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(CreateSkillCommand(dto.name))
    return ApiResponse.ok(result, "Skill created successfully")


@controller.get("", public=True, summary="List all skills (public)")
async def list_skills(query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(ListSkillsQuery())
    return ApiResponse.ok(result, "Skills retrieved successfully")


@controller.patch(
    "/{id}", permissions=[Permission.SKILL_UPDATE], summary="Update a skill (Admin only)"
)
async def update(id: str, dto: UpdateSkillDto, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(UpdateSkillCommand(id, dto.name))
    return ApiResponse.ok(result, "Skill updated successfully")


@controller.delete(
    "/{id}",
    permissions=[Permission.SKILL_DELETE],
    status_code=204,
    summary="Delete a skill (Admin only)",
)
async def delete(id: str, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(DeleteSkillCommand(id))
    return Response(status_code=204)
