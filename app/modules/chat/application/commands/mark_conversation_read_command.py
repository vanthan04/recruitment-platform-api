from __future__ import annotations

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.utils.time import utcnow
from app.modules.chat.domain.exceptions.chat_exceptions import ConversationNotFoundException
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository


class MarkConversationReadCommand(Command[None]):
    def __init__(self, user_id: str, conversation_id: str) -> None:
        self.user_id = user_id
        self.conversation_id = conversation_id


@command_handler(MarkConversationReadCommand)
class MarkConversationReadHandler(ICommandHandler[MarkConversationReadCommand, None]):
    def __init__(self, conversation_repository: IConversationRepository) -> None:
        self._conversations = conversation_repository

    async def execute(self, command: MarkConversationReadCommand) -> None:
        conversation = await self._conversations.find_by_id(command.conversation_id)
        if conversation is None:
            raise ConversationNotFoundException(command.conversation_id)
        conversation.ensure_member(command.user_id)

        await self._conversations.mark_member_read(
            command.conversation_id, command.user_id, utcnow()
        )
