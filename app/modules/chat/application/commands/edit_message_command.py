from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.application.utils.ensure_conversation_open import ensure_conversation_open
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ConversationNotFoundException,
    MessageNotFoundException,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.infrastructure.events.message_updated_event import (
    MESSAGE_UPDATED_EVENT,
    MessageUpdatedEvent,
)


class EditMessageCommand(Command[MessageResponseDto]):
    def __init__(self, user_id: str, message_id: str, content: str) -> None:
        self.user_id = user_id
        self.message_id = message_id
        self.content = content


@command_handler(EditMessageCommand)
class EditMessageHandler(ICommandHandler[EditMessageCommand, MessageResponseDto]):
    def __init__(
        self,
        message_repository: IMessageRepository,
        conversation_repository: IConversationRepository,
        event_bus: EventBus,
        attachment_url_resolver: MessageAttachmentUrlResolver,
        application_lookup: IChatApplicationLookupPort,
    ) -> None:
        self._messages = message_repository
        self._conversations = conversation_repository
        self._events = event_bus
        self._urls = attachment_url_resolver
        self._applications = application_lookup

    async def execute(self, command: EditMessageCommand) -> MessageResponseDto:
        message = await self._messages.find_by_id(command.message_id)
        if message is None:
            raise MessageNotFoundException(command.message_id)

        message.ensure_sender(command.user_id)

        conversation = await self._conversations.find_by_id(message.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(message.conversation_id)
        conversation.ensure_member(command.user_id)
        # Editing rewrites what the other side already saw — as much a new
        # message as sending one. (Deleting is deliberately still allowed.)
        await ensure_conversation_open(self._applications, conversation.application_id)

        message.edit(command.content)

        updated = await self._messages.update(message)
        # A TEXT message can still carry attachments whose stored key must
        # never be returned or broadcast raw.
        dto = await self._urls.resolve(MessageResponseMapper.to_dto(updated))

        self._events.emit(
            MESSAGE_UPDATED_EVENT,
            MessageUpdatedEvent(
                message=dto,
                conversation_id=conversation.id,
                sender_id=command.user_id,
                recipient_id=conversation.other_participant_id(command.user_id),
            ),
        )
        return dto
