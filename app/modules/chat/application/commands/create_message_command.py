from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.events.event_bus import EventBus
from app.modules.chat.application.dto.message_response_dto import MessageResponseDto
from app.modules.chat.application.mappers.message_response_mapper import MessageResponseMapper
from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.application.ports.job_lookup_port import IChatJobLookupPort
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.application.utils.ensure_conversation_open import ensure_conversation_open
from app.modules.chat.domain.entities.message import Message
from app.modules.chat.domain.entities.message_attachment import MessageAttachment
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ConversationNotFoundException,
    EmptyMessageException,
    InvalidAttachmentUrlException,
    SystemMessageNotAllowedException,
    TooManyAttachmentsException,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.domain.value_objects.message_type import MessageType
from app.modules.chat.infrastructure.events.message_sent_event import (
    MESSAGE_SENT_EVENT,
    MessageSentEvent,
)
from app.modules.file_upload.domain.value_objects.upload_folder import (
    UploadFolder,
    is_private_upload_key,
)

MAX_ATTACHMENTS_PER_MESSAGE = 5


@dataclass(frozen=True, kw_only=True)
class CreateMessageAttachmentInput:
    file_name: str
    file_key: str
    """Storage key from POST /files/upload?folder=chat-attachments — never a URL."""
    mime_type: str
    file_size: int


class CreateMessageCommand(Command[MessageResponseDto]):
    def __init__(
        self,
        sender_id: str,
        conversation_id: str,
        client_message_id: str,
        content: str,
        message_type: MessageType = MessageType.TEXT,
        attachments: list[CreateMessageAttachmentInput] | None = None,
    ) -> None:
        self.sender_id = sender_id
        self.conversation_id = conversation_id
        self.client_message_id = client_message_id
        self.content = content
        self.message_type = message_type
        self.attachments = attachments or []


@command_handler(CreateMessageCommand)
class CreateMessageHandler(ICommandHandler[CreateMessageCommand, MessageResponseDto]):
    def __init__(
        self,
        conversation_repository: IConversationRepository,
        message_repository: IMessageRepository,
        job_lookup: IChatJobLookupPort,
        event_bus: EventBus,
        attachment_url_resolver: MessageAttachmentUrlResolver,
        application_lookup: IChatApplicationLookupPort,
    ) -> None:
        self._conversations = conversation_repository
        self._messages = message_repository
        self._jobs = job_lookup
        self._events = event_bus
        self._urls = attachment_url_resolver
        self._applications = application_lookup

    async def execute(self, command: CreateMessageCommand) -> MessageResponseDto:
        conversation = await self._conversations.find_by_id(command.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(command.conversation_id)
        conversation.ensure_member(command.sender_id)

        # Idempotency — a REST retry, a WS reconnect-resend or a double click all
        # collapse onto the same row via this lookup + the DB's unique constraint.
        existing = await self._messages.find_by_client_message_id(
            command.conversation_id, command.client_message_id
        )
        if existing is not None:
            return await self._urls.resolve(MessageResponseMapper.to_dto(existing))

        # After the idempotency lookup on purpose: replaying a send that
        # succeeded before the application ended still returns that message.
        await ensure_conversation_open(self._applications, conversation.application_id)

        if command.message_type == MessageType.SYSTEM:
            raise SystemMessageNotAllowedException()
        if len(command.attachments) > MAX_ATTACHMENTS_PER_MESSAGE:
            raise TooManyAttachmentsException(MAX_ATTACHMENTS_PER_MESSAGE)
        if not command.content.strip() and not command.attachments:
            raise EmptyMessageException()
        # A key that isn't exactly what our own upload flow produces is a
        # tracking-pixel/phishing vector dressed up as an attachment. The DTO
        # already checks the shape; re-checked here at the domain boundary.
        for attachment in command.attachments:
            if not is_private_upload_key(UploadFolder.CHAT_ATTACHMENTS, attachment.file_key):
                raise InvalidAttachmentUrlException()

        message = Message(
            conversation_id=command.conversation_id,
            sender_id=command.sender_id,
            content=command.content.strip(),
            message_type=command.message_type,
            client_message_id=command.client_message_id,
            attachments=[
                MessageAttachment(
                    file_name=a.file_name,
                    file_url=a.file_key,
                    mime_type=a.mime_type,
                    file_size=a.file_size,
                )
                for a in command.attachments
            ],
        )

        saved = await self._messages.create_and_touch_conversation(message)

        recipient_id = conversation.other_participant_id(command.sender_id)
        job = await self._jobs.find_by_id(conversation.job_id)
        dto = await self._urls.resolve(MessageResponseMapper.to_dto(saved))
        self._events.emit(
            MESSAGE_SENT_EVENT,
            MessageSentEvent(
                message=dto,
                conversation_id=command.conversation_id,
                sender_id=command.sender_id,
                recipient_id=recipient_id,
                job_title=job.title if job else "một vị trí",
                preview=saved.display_content()[:120],
            ),
        )
        return dto
