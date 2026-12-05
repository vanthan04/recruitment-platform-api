from __future__ import annotations

from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.module import Module
from app.modules.notification.application.commands.create_notification_command import (
    CreateNotificationHandler,
)
from app.modules.notification.application.commands.mark_all_as_read_command import (
    MarkAllAsReadHandler,
)
from app.modules.notification.application.commands.mark_as_read_command import MarkAsReadHandler
from app.modules.notification.application.queries.list_my_notifications_query import (
    ListMyNotificationsHandler,
)
from app.modules.notification.domain.ports.notification_service_port import INotificationService
from app.modules.notification.domain.repositories.notification_repository import (
    INotificationRepository,
)
from app.modules.notification.infrastructure.listeners.application_events_listener import (
    ApplicationEventsListener,
)
from app.modules.notification.infrastructure.persistence.sqlalchemy.notification_sqlalchemy_repository import (  # noqa: E501
    NotificationSqlAlchemyRepository,
)
from app.modules.notification.infrastructure.repositories.notification_infra_repository import (
    NotificationInfraRepository,
)
from app.modules.notification.infrastructure.services.notification_service import (
    NotificationService,
)
from app.modules.notification.presentation.controllers.notification_controller import (
    notification_controller,
)


def _providers(container: Container) -> None:
    container.bind(NotificationSqlAlchemyRepository)
    container.bind(INotificationRepository, NotificationInfraRepository)
    # Exported: other modules (e.g. chat) depend on this, not on CreateNotificationCommand.
    container.bind(INotificationService, NotificationService)
    container.bind(ApplicationEventsListener)


def _on_startup(container: Container) -> None:
    # @OnEvent(...) registration.
    container.resolve(ApplicationEventsListener).register(container.resolve(EventBus))


notification_module = Module(
    name="notification",
    providers=_providers,
    command_handlers=[CreateNotificationHandler, MarkAsReadHandler, MarkAllAsReadHandler],
    query_handlers=[ListMyNotificationsHandler],
    controllers=[notification_controller],
    on_startup=_on_startup,
)
