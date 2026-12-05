from __future__ import annotations

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.user.application.commands.update_profile_command import UpdateProfileCommand
from app.modules.user.application.queries.get_my_profile_query import GetMyProfileQuery
from app.modules.user.domain.repositories.user_repository import ProfilePatch
from app.modules.user.presentation.dtos.user_dtos import UpdateProfileDto

user_controller = Controller("/users", tags=["users"])
controller = user_controller


@controller.get(
    "/me", permissions=[Permission.PROFILE_READ_OWN], summary="Get own profile information"
)
async def get_me(me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetMyProfileQuery(me.id))
    return ApiResponse.ok(result, "Profile retrieved successfully")


@controller.patch(
    "/profile",
    permissions=[Permission.PROFILE_UPDATE_OWN],
    summary="Update own profile information",
)
async def update_profile(
    me: CurrentUser, dto: UpdateProfileDto, command_bus: CommandBus = Inject(CommandBus)
):
    # Only the properties the client actually sent are written; `null` clears a field.
    sent = dto.model_fields_set
    patch = ProfilePatch(
        **{
            name: getattr(dto, name)
            for name in ("full_name", "phone_number", "gender", "birth_date", "avatar_url")
            if name in sent and not (name == "full_name" and dto.full_name is None)
        }
    )
    result = await command_bus.execute(UpdateProfileCommand(me.id, patch))
    return ApiResponse.ok(None, result.message)
