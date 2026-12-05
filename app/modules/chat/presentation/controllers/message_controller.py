from __future__ import annotations

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus
from app.common.dtos.api_response import ApiResponse
from app.common.guards.guards import CurrentUser, Inject
from app.modules.chat.application.commands.delete_message_command import DeleteMessageCommand
from app.modules.chat.application.commands.edit_message_command import EditMessageCommand
from app.modules.chat.presentation.dtos.chat_dtos import EditMessageDto

# JwtAuthGuard only: sender-only rules live in the handlers.
message_controller = Controller("/messages", tags=["messages"])
controller = message_controller


@controller.patch("/{id}", summary="Edit a text message (sender only)")
async def edit(
    id: str, me: CurrentUser, dto: EditMessageDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(EditMessageCommand(me.id, id, dto.content))
    return ApiResponse.ok(result, "Message updated")


@controller.delete("/{id}", summary="Soft-delete a message (sender only)")
async def remove(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    result = await command_bus.execute(DeleteMessageCommand(me.id, id))
    return ApiResponse.ok(result, "Message deleted")
