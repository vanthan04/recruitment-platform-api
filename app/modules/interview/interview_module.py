from __future__ import annotations

from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.module import CronJob, Module
from app.modules.interview.application.commands.cancel_interview_command import (
    CancelInterviewHandler,
)
from app.modules.interview.application.commands.complete_interview_command import (
    CompleteInterviewHandler,
)
from app.modules.interview.application.commands.end_interview_session_command import (
    EndInterviewSessionHandler,
)
from app.modules.interview.application.commands.mark_interview_no_show_command import (
    MarkInterviewNoShowHandler,
)
from app.modules.interview.application.commands.record_monitoring_consent_command import (
    RecordMonitoringConsentHandler,
)
from app.modules.interview.application.commands.reschedule_interview_command import (
    RescheduleInterviewHandler,
)
from app.modules.interview.application.commands.schedule_interview_command import (
    ScheduleInterviewHandler,
)
from app.modules.interview.application.commands.send_interview_reminders_command import (
    SendInterviewRemindersHandler,
)
from app.modules.interview.application.commands.start_interview_session_command import (
    StartInterviewSessionHandler,
)
from app.modules.interview.application.jobs.send_interview_reminders_cron import (
    SEND_INTERVIEW_REMINDERS_TRIGGER,
    SendInterviewRemindersCron,
)
from app.modules.interview.application.ports.application_lookup_port import (
    IInterviewApplicationLookupPort,
)
from app.modules.interview.application.ports.interview_room_provider_port import (
    IInterviewRoomProvider,
)
from app.modules.interview.application.ports.job_lookup_port import IInterviewJobLookupPort
from app.modules.interview.application.ports.mail_port import IInterviewMailPort
from app.modules.interview.application.ports.user_lookup_port import IInterviewUserLookupPort
from app.modules.interview.application.queries.get_interview_query import GetInterviewHandler
from app.modules.interview.application.queries.get_room_join_info_query import (
    GetRoomJoinInfoHandler,
)
from app.modules.interview.application.queries.list_interview_sessions_query import (
    ListInterviewSessionsHandler,
)
from app.modules.interview.application.queries.list_interviews_by_application_query import (
    ListInterviewsByApplicationHandler,
)
from app.modules.interview.application.queries.list_my_interviews_query import (
    ListMyInterviewsHandler,
)
from app.modules.interview.domain.repositories.interview_read_repository import (
    IInterviewReadRepository,
)
from app.modules.interview.domain.repositories.interview_schedule_repository import (
    IInterviewScheduleRepository,
)
from app.modules.interview.domain.repositories.interview_session_repository import (
    IInterviewSessionRepository,
)
from app.modules.interview.infrastructure.adapters.lookup_adapters import (
    InterviewApplicationLookupAdapter,
    InterviewJobLookupAdapter,
    InterviewMailAdapter,
    InterviewUserLookupAdapter,
)
from app.modules.interview.infrastructure.adapters.p2p_room_provider import (
    P2pRoomProvider,
    room_provider_factory,
)
from app.modules.interview.infrastructure.gateways.interview_room_gateway import (
    InterviewRoomGateway,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_read_sqlalchemy_repository import (  # noqa: E501
    InterviewReadSqlAlchemyRepository,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_schedule_sqlalchemy_repository import (  # noqa: E501
    InterviewScheduleSqlAlchemyRepository,
)
from app.modules.interview.infrastructure.persistence.sqlalchemy.interview_session_sqlalchemy_repository import (  # noqa: E501
    InterviewSessionSqlAlchemyRepository,
)
from app.modules.interview.infrastructure.repositories.interview_read_infra_repository import (
    InterviewReadInfraRepository,
)
from app.modules.interview.infrastructure.repositories.interview_schedule_infra_repository import (  # noqa: E501
    InterviewScheduleInfraRepository,
)
from app.modules.interview.infrastructure.repositories.interview_session_infra_repository import (  # noqa: E501
    InterviewSessionInfraRepository,
)
from app.modules.interview.presentation.controllers.interview_controller import (
    interview_controller,
)


def _providers(container: Container) -> None:
    container.bind(InterviewScheduleSqlAlchemyRepository)
    container.bind(InterviewSessionSqlAlchemyRepository)
    container.bind(InterviewReadSqlAlchemyRepository)
    container.bind(IInterviewScheduleRepository, InterviewScheduleInfraRepository)
    container.bind(IInterviewSessionRepository, InterviewSessionInfraRepository)
    # Also read by the monitoring module's interview-access adapter.
    container.bind(IInterviewReadRepository, InterviewReadInfraRepository)

    container.bind(IInterviewApplicationLookupPort, InterviewApplicationLookupAdapter)
    container.bind(IInterviewJobLookupPort, InterviewJobLookupAdapter)
    container.bind(IInterviewUserLookupPort, InterviewUserLookupAdapter)
    container.bind(IInterviewMailPort, InterviewMailAdapter)

    container.bind(P2pRoomProvider)
    container.bind_factory(IInterviewRoomProvider, room_provider_factory)

    container.bind(InterviewRoomGateway)
    container.bind(SendInterviewRemindersCron)


def _on_startup(container: Container) -> None:
    # @OnEvent(...) registrations: session revoked and room closed.
    container.resolve(InterviewRoomGateway).register(container.resolve(EventBus))


interview_module = Module(
    name="interview",
    providers=_providers,
    command_handlers=[
        ScheduleInterviewHandler,
        RescheduleInterviewHandler,
        CancelInterviewHandler,
        CompleteInterviewHandler,
        MarkInterviewNoShowHandler,
        StartInterviewSessionHandler,
        EndInterviewSessionHandler,
        # Dispatched over the shared CommandBus by the monitoring gateway.
        RecordMonitoringConsentHandler,
        SendInterviewRemindersHandler,
    ],
    query_handlers=[
        GetInterviewHandler,
        ListMyInterviewsHandler,
        ListInterviewSessionsHandler,
        ListInterviewsByApplicationHandler,
        GetRoomJoinInfoHandler,
    ],
    controllers=[interview_controller],
    cron_jobs=[
        CronJob(
            "send-interview-reminders", SendInterviewRemindersCron, SEND_INTERVIEW_REMINDERS_TRIGGER
        )
    ],
    gateways=[InterviewRoomGateway],
    on_startup=_on_startup,
)
