from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.ports.job_lookup_port import IChatJobLookupPort
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.exceptions.chat_exceptions import ConversationNotFoundException
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_sent_event import (
    MESSAGE_SENT_EVENT,
    MessageSentEvent,
)


class CreateSystemMessageCommand(Command[MessageResponseDto]):
    """Posts a system line (e.g. "the application moved to Interview"). Internal
    only — no REST/WS entry point; CreateMessageHandler still refuses SYSTEM.

    ``sender_id`` is the member the event is attributed to: the line is stored as
    their message, so it counts as unread for the other participant only.
    """

    def __init__(
        self, conversation_id: str, sender_id: str, content: str, client_message_id: str
    ) -> None:
        self.conversation_id = conversation_id
        self.sender_id = sender_id
        self.content = content
        self.client_message_id = client_message_id


@command_handler(CreateSystemMessageCommand)
class CreateSystemMessageHandler(ICommandHandler[CreateSystemMessageCommand, MessageResponseDto]):
    def __init__(
        self,
        conversation_repository: IConversationRepository,
        message_repository: IMessageRepository,
        job_lookup: IChatJobLookupPort,
        event_bus: EventBus,
    ) -> None:
        self._conversations = conversation_repository
        self._messages = message_repository
        self._jobs = job_lookup
        self._events = event_bus

    async def execute(self, command: CreateSystemMessageCommand) -> MessageResponseDto:
        conversation = await self._conversations.find_by_id(command.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(command.conversation_id)
        conversation.ensure_member(command.sender_id)

        # Already posted (a redelivered event): return it, don't broadcast again.
        existing = await self._messages.find_by_client_message_id(
            command.conversation_id, command.client_message_id
        )
        if existing is not None:
            return MessageResponseMapper.to_dto(existing)

        # Deliberately no ensure_conversation_open: the line announcing
        # REJECTED/WITHDRAWN is exactly what a now read-only conversation shows.
        saved = await self._messages.create_and_touch_conversation(
            Message(
                conversation_id=command.conversation_id,
                sender_id=command.sender_id,
                content=command.content,
                message_type=MessageType.SYSTEM,
                client_message_id=command.client_message_id,
            )
        )

        job = await self._jobs.find_by_id(conversation.job_id)
        dto = MessageResponseMapper.to_dto(saved)
        self._events.emit(
            MESSAGE_SENT_EVENT,
            MessageSentEvent(
                message=dto,
                conversation_id=command.conversation_id,
                sender_id=command.sender_id,
                recipient_id=conversation.other_participant_id(command.sender_id),
                job_title=job.title if job else "một vị trí",
                preview=saved.display_content()[:120],
            ),
        )
        return dto
