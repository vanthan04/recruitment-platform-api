from __future__ import annotations

from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.module import Module
from app.modules.chat.application.commands.create_conversation_command import (
    CreateConversationHandler,
)
from app.modules.chat.application.commands.create_message_command import CreateMessageHandler
from app.modules.chat.application.commands.create_system_message_command import (
    CreateSystemMessageHandler,
)
from app.modules.chat.application.commands.delete_message_command import DeleteMessageHandler
from app.modules.chat.application.commands.edit_message_command import EditMessageHandler
from app.modules.chat.application.commands.mark_conversation_read_command import (
    MarkConversationReadHandler,
)
from app.modules.chat.application.ports.application_lookup_port import IChatApplicationLookupPort
from app.modules.chat.application.ports.chat_notification_port import IChatNotificationPort
from app.modules.chat.application.ports.job_lookup_port import IChatJobLookupPort
from app.modules.chat.application.ports.user_lookup_port import IChatUserLookupPort
from app.modules.chat.application.queries.get_conversation_query import GetConversationHandler
from app.modules.chat.application.queries.get_unread_message_count_query import (
    GetUnreadMessageCountHandler,
)
from app.modules.chat.application.queries.list_messages_query import ListMessagesHandler
from app.modules.chat.application.queries.list_my_conversations_query import (
    ListMyConversationsHandler,
)
from app.modules.chat.application.services.message_attachment_url_resolver import (
    MessageAttachmentUrlResolver,
)
from app.modules.chat.domain.repositories.conversation_repository import IConversationRepository
from app.modules.chat.domain.repositories.message_repository import IMessageRepository
from app.modules.chat.infrastructure.adapters.application_lookup_adapter import (
    ChatApplicationLookupAdapter,
)
from app.modules.chat.infrastructure.adapters.chat_notification_adapter import (
    ChatNotificationAdapter,
)
from app.modules.chat.infrastructure.adapters.job_lookup_adapter import ChatJobLookupAdapter
from app.modules.chat.infrastructure.adapters.user_lookup_adapter import ChatUserLookupAdapter
from app.modules.chat.infrastructure.gateways.chat_gateway import ChatGateway
from app.modules.chat.infrastructure.listeners.application_status_system_message_listener import (
    ApplicationStatusSystemMessageListener,
)
from app.modules.chat.infrastructure.listeners.chat_events_listener import ChatEventsListener
from app.modules.chat.infrastructure.persistence.sqlalchemy.conversation_sqlalchemy_repository import (  # noqa: E501
    ConversationSqlAlchemyRepository,
)
from app.modules.chat.infrastructure.persistence.sqlalchemy.message_sqlalchemy_repository import (
    MessageSqlAlchemyRepository,
)
from app.modules.chat.infrastructure.repositories.conversation_infra_repository import (
    ConversationInfraRepository,
)
from app.modules.chat.infrastructure.repositories.message_infra_repository import (
    MessageInfraRepository,
)
from app.modules.chat.infrastructure.services.chat_presence_service import ChatPresenceService
from app.modules.chat.infrastructure.services.chat_rate_limiter_service import (
    ChatRateLimiterService,
    chat_rate_limiter_factory,
)
from app.modules.chat.presentation.controllers.conversation_controller import (
    conversation_controller,
)
from app.modules.chat.presentation.controllers.message_controller import message_controller


def _providers(container: Container) -> None:
    container.bind(ConversationSqlAlchemyRepository)
    container.bind(MessageSqlAlchemyRepository)
    container.bind(IConversationRepository, ConversationInfraRepository)
    container.bind(IMessageRepository, MessageInfraRepository)
    container.bind(IChatJobLookupPort, ChatJobLookupAdapter)
    container.bind(IChatApplicationLookupPort, ChatApplicationLookupAdapter)
    container.bind(IChatUserLookupPort, ChatUserLookupAdapter)
    container.bind(IChatNotificationPort, ChatNotificationAdapter)

    container.bind(ChatGateway)
    container.bind(ChatPresenceService)
    container.bind_factory(ChatRateLimiterService, chat_rate_limiter_factory)
    container.bind(ChatEventsListener)
    container.bind(ApplicationStatusSystemMessageListener)
    container.bind(MessageAttachmentUrlResolver)


def _on_startup(container: Container) -> None:
    # @OnEvent(...) registrations: the gateway's broadcasts and both listeners.
    event_bus = container.resolve(EventBus)
    container.resolve(ChatGateway).register(event_bus)
    container.resolve(ChatEventsListener).register(event_bus)
    container.resolve(ApplicationStatusSystemMessageListener).register(event_bus)


chat_module = Module(
    name="chat",
    providers=_providers,
    command_handlers=[
        CreateConversationHandler,
        CreateMessageHandler,
        CreateSystemMessageHandler,
        EditMessageHandler,
        DeleteMessageHandler,
        MarkConversationReadHandler,
    ],
    query_handlers=[
        ListMyConversationsHandler,
        GetConversationHandler,
        ListMessagesHandler,
        GetUnreadMessageCountHandler,
    ],
    controllers=[conversation_controller, message_controller],
    gateways=[ChatGateway],
    on_startup=_on_startup,
)
