from __future__ import annotations

from typing import Annotated

from fastapi import Query

from app.common.controller import Controller
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.dtos.api_response import ApiResponse
from app.common.dtos.page_options import PageOptionsDto
from app.common.enums.permission import Permission
from app.common.guards.guards import CurrentUser, Inject
from app.modules.chat.application.commands.create_conversation_command import (
    CreateConversationCommand,
)
from app.modules.chat.application.commands.create_message_command import CreateMessageCommand
from app.modules.chat.application.commands.mark_conversation_read_command import (
    MarkConversationReadCommand,
)
from app.modules.chat.application.queries.get_conversation_query import GetConversationQuery
from app.modules.chat.application.queries.get_unread_message_count_query import (
    GetUnreadMessageCountQuery,
)
from app.modules.chat.application.queries.list_messages_query import ListMessagesQuery
from app.modules.chat.application.queries.list_my_conversations_query import (
    ListMyConversationsQuery,
)
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.presentation.dtos.chat_dtos import (
    CreateConversationDto,
    CreateMessageDto,
    ListMessagesDto,
)

conversation_controller = Controller("/conversations", tags=["conversations"])
controller = conversation_controller


@controller.post(
    "",
    permissions=[Permission.CONVERSATION_CREATE],
    summary="Start (or resume) the conversation for an accepted application (Recruiter only)",
)
async def create(
    me: CurrentUser, dto: CreateConversationDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(CreateConversationCommand(me.id, dto.application_id))
    return ApiResponse.ok(result, "Conversation ready")


@controller.get("", summary="List my conversations")
async def list_conversations(
    me: CurrentUser,
    query: Annotated[PageOptionsDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListMyConversationsQuery(me.id, query.page, query.limit))
    return ApiResponse.ok(
        result.conversations,
        "Conversations retrieved successfully",
        {"total": result.total, "page": result.page, "limit": result.limit},
    )


# Declared before "/{id}" so "unread-count" is not captured as an id.
@controller.get("/unread-count", summary="Total unread messages across all my conversations")
async def unread_count(me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetUnreadMessageCountQuery(me.id))
    return ApiResponse.ok(result, "Unread count retrieved successfully")


@controller.get("/{id}", summary="Get one conversation (member only)")
async def get_one(id: str, me: CurrentUser, query_bus: QueryBus = Inject(QueryBus)):
    result = await query_bus.execute(GetConversationQuery(me.id, id))
    return ApiResponse.ok(result, "Conversation retrieved successfully")


@controller.get("/{id}/messages", summary="Paginate messages, newest page first (member only)")
async def list_messages(
    id: str,
    me: CurrentUser,
    query: Annotated[ListMessagesDto, Query()],
    query_bus: QueryBus = Inject(QueryBus),
):
    result = await query_bus.execute(ListMessagesQuery(me.id, id, query.cursor, query.limit))
    return ApiResponse.ok(
        result.items, "Messages retrieved successfully", {"nextCursor": result.next_cursor}
    )


@controller.post("/{id}/messages", throttle=30, summary="Send a message (member only)")
async def send_message(
    id: str, me: CurrentUser, dto: CreateMessageDto, command_bus: CommandBus = Inject(CommandBus)
):
    result = await command_bus.execute(
        CreateMessageCommand(
            me.id,
            id,
            dto.client_message_id,
            dto.content,
            dto.message_type or MessageType.TEXT,
            dto.attachment_inputs(),
        )
    )
    return ApiResponse.ok(result, "Message sent")


@controller.post(
    "/{id}/read", status_code=200, summary="Mark a conversation as read up to now (member only)"
)
async def mark_read(id: str, me: CurrentUser, command_bus: CommandBus = Inject(CommandBus)):
    await command_bus.execute(MarkConversationReadCommand(me.id, id))
    return ApiResponse.ok(None, "Conversation marked as read")
