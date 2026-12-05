from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ConversationNotFoundException,
    MessageNotFoundException,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.infrastructure.events.message_deleted_event import (
    MESSAGE_DELETED_EVENT,
    MessageDeletedEvent,
)


class DeleteMessageCommand(Command[MessageResponseDto]):
    def __init__(self, user_id: str, message_id: str) -> None:
        self.user_id = user_id
        self.message_id = message_id


@command_handler(DeleteMessageCommand)
class DeleteMessageHandler(ICommandHandler[DeleteMessageCommand, MessageResponseDto]):
    def __init__(
        self,
        message_repository: IMessageRepository,
        conversation_repository: IConversationRepository,
        event_bus: EventBus,
    ) -> None:
        self._messages = message_repository
        self._conversations = conversation_repository
        self._events = event_bus

    async def execute(self, command: DeleteMessageCommand) -> MessageResponseDto:
        message = await self._messages.find_by_id(command.message_id)
        if message is None:
            raise MessageNotFoundException(command.message_id)

        message.ensure_sender(command.user_id)

        conversation = await self._conversations.find_by_id(message.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(message.conversation_id)
        conversation.ensure_member(command.user_id)

        message.soft_delete()

        updated = await self._messages.update(message)
        # A deleted message's DTO has no attachments: nothing to sign.
        dto = MessageResponseMapper.to_dto(updated)

        self._events.emit(
            MESSAGE_DELETED_EVENT,
            MessageDeletedEvent(
                message=dto,
                conversation_id=conversation.id,
                sender_id=command.user_id,
                recipient_id=conversation.other_participant_id(command.user_id),
            ),
        )
        return dto
