from __future__ import annotations

from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.domain.exceptions.chat_exceptions import (
    ChatApplicationNotFoundException,
    ConversationClosedException,
)
from app.modules.chat.domain.value_objects.chat_eligible_application_status import (
    is_chat_closed_application_status,
)


async def ensure_conversation_open(
    application_lookup: IChatApplicationLookupPort, application_id: str
) -> None:
    """Guards anything that adds to a conversation (send, edit): refuses once its
    application ended in REJECTED/WITHDRAWN. Read from the application every time
    rather than copied onto the conversation, so it can't drift."""
    application = await application_lookup.find_by_id(application_id)
    # A conversation is deleted with its application (cascade): a missing one
    # means something is badly off — don't let a write through.
    if application is None:
        raise ChatApplicationNotFoundException(application_id)
    if is_chat_closed_application_status(application.status):
        raise ConversationClosedException()
