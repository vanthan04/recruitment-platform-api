from __future__ import annotations

import logging
from collections.abc import Callable

from app.common.cqrs.bus import CommandBus
from app.common.events.event_bus import EventBus
from app.modules.application.infrastructure.events.application_status_changed_event import (
    APPLICATION_STATUS_CHANGED_EVENT,
    ApplicationStatusChangedEvent,
)
from app.modules.application.infrastructure.events.application_withdrawn_event import (
    APPLICATION_WITHDRAWN_EVENT,
    ApplicationWithdrawnEvent,
)
from app.modules.chat.application.commands.create_system_message_command import (
    CreateSystemMessageCommand,
)
from app.modules.chat.application.utils.system_message_text import (
    application_status_changed_text,
    application_status_system_message_key,
)
from app.modules.chat.domain.entities.conversation import Conversation
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository

logger = logging.getLogger("ApplicationStatusSystemMessageListener")


class ApplicationStatusSystemMessageListener:
    """Mirrors an application's status change into its conversation, if any.

    - application.status_changed — the recruiter moved it: the line is
      attributed to the conversation's recruiter.
    - application.withdrawn — the candidate withdrew: attributed to the
      candidate, so it counts as unread for the recruiter.
    """

    def __init__(
        self, conversation_repository: IConversationRepository, command_bus: CommandBus
    ) -> None:
        self._conversations = conversation_repository
        self._commands = command_bus

    def register(self, event_bus: EventBus) -> None:
        event_bus.on(APPLICATION_STATUS_CHANGED_EVENT, self.handle_status_changed)
        event_bus.on(APPLICATION_WITHDRAWN_EVENT, self.handle_withdrawn)

    async def handle_status_changed(self, event: ApplicationStatusChangedEvent) -> None:
        await self._post_status_line(event.application_id, event.status, lambda c: c.recruiter_id)

    async def handle_withdrawn(self, event: ApplicationWithdrawnEvent) -> None:
        await self._post_status_line(event.application_id, "WITHDRAWN", lambda c: c.candidate_id)

    async def _post_status_line(
        self, application_id: str, status: str, actor_of: Callable[[Conversation], str]
    ) -> None:
        # Best-effort side effect: the status change itself already committed.
        try:
            conversation = await self._conversations.find_by_application_id(application_id)
            if conversation is None:
                return  # no chat opened for this application

            await self._commands.execute(
                CreateSystemMessageCommand(
                    conversation.id,
                    actor_of(conversation),
                    application_status_changed_text(status),
                    application_status_system_message_key(application_id, status),
                )
            )
        except Exception:
            logger.exception(
                "Failed to post status line for application %s (%s)", application_id, status
            )
