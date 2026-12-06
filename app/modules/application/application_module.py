from __future__ import annotations

from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.module import Module
from app.modules.application.application.commands.add_application_note_command import (
    AddApplicationNoteHandler,
)
from app.modules.application.application.commands.apply_job_command import ApplyJobHandler
from app.modules.application.application.commands.delete_application_note_command import (
    DeleteApplicationNoteHandler,
)
from app.modules.application.application.commands.set_application_starred_command import (
    SetApplicationStarredHandler,
)
from app.modules.application.application.commands.update_application_status_command import (
    UpdateApplicationStatusHandler,
)
from app.modules.application.application.commands.withdraw_application_command import (
    WithdrawApplicationHandler,
)
from app.modules.application.application.ports.cv_lookup_port import ICvLookupPort
from app.modules.application.application.ports.job_lookup_port import IJobLookupPort
from app.modules.application.application.ports.mail_port import IApplicationMailPort
from app.modules.application.application.ports.user_lookup_port import (
    IApplicationUserLookupPort,
)
from app.modules.application.application.queries.get_application_status_history_query import (
    GetApplicationStatusHistoryHandler,
)
from app.modules.application.application.queries.get_job_stats_query import GetJobStatsHandler
from app.modules.application.application.queries.list_application_notes_query import (
    ListApplicationNotesHandler,
)
from app.modules.application.application.queries.list_applications_by_job_query import (
    ListApplicationsByJobHandler,
)
from app.modules.application.application.queries.list_my_applications_query import (
    ListMyApplicationsHandler,
)
from app.modules.application.domain.repositories.application_annotation_repository import (
    IApplicationAnnotationRepository,
)
from app.modules.application.domain.repositories.application_status_history_repository import (
    IApplicationStatusHistoryRepository,
)
from app.modules.application.domain.repositories.job_application_repository import (
    IJobApplicationRepository,
)
from app.modules.application.infrastructure.adapters.cv_lookup_adapter import CvLookupAdapter
from app.modules.application.infrastructure.adapters.job_lookup_adapter import JobLookupAdapter
from app.modules.application.infrastructure.adapters.mail_adapter import ApplicationMailAdapter
from app.modules.application.infrastructure.adapters.user_lookup_adapter import (
    ApplicationUserLookupAdapter,
)
from app.modules.application.infrastructure.listeners.application_submitted_mail_listener import (  # noqa: E501
    ApplicationSubmittedMailListener,
)
from app.modules.application.infrastructure.persistence.sqlalchemy.application_annotation_sqlalchemy_repository import (  # noqa: E501
    ApplicationAnnotationSqlAlchemyRepository,
)
from app.modules.application.infrastructure.persistence.sqlalchemy.application_status_history_sqlalchemy_repository import (  # noqa: E501
    ApplicationStatusHistorySqlAlchemyRepository,
)
from app.modules.application.infrastructure.persistence.sqlalchemy.job_application_sqlalchemy_repository import (  # noqa: E501
    JobApplicationSqlAlchemyRepository,
)
from app.modules.application.infrastructure.repositories.application_annotation_infra_repository import (  # noqa: E501
    ApplicationAnnotationInfraRepository,
)
from app.modules.application.infrastructure.repositories.application_status_history_infra_repository import (  # noqa: E501
    ApplicationStatusHistoryInfraRepository,
)
from app.modules.application.infrastructure.repositories.job_application_infra_repository import (
    JobApplicationInfraRepository,
)
from app.modules.application.presentation.controllers.job_application_controller import (
    job_application_controller,
)


def _providers(container: Container) -> None:
    container.bind(JobApplicationSqlAlchemyRepository)
    container.bind(ApplicationStatusHistorySqlAlchemyRepository)
    container.bind(ApplicationAnnotationSqlAlchemyRepository)
    # Exported (chat, interview etc. read applications through it).
    container.bind(IJobApplicationRepository, JobApplicationInfraRepository)
    container.bind(IApplicationStatusHistoryRepository, ApplicationStatusHistoryInfraRepository)
    container.bind(IApplicationAnnotationRepository, ApplicationAnnotationInfraRepository)
    container.bind(IJobLookupPort, JobLookupAdapter)
    container.bind(ICvLookupPort, CvLookupAdapter)
    container.bind(IApplicationUserLookupPort, ApplicationUserLookupAdapter)
    container.bind(IApplicationMailPort, ApplicationMailAdapter)
    container.bind(ApplicationSubmittedMailListener)


def _on_startup(container: Container) -> None:
    container.resolve(ApplicationSubmittedMailListener).register(container.resolve(EventBus))


application_module = Module(
    name="application",
    providers=_providers,
    command_handlers=[
        ApplyJobHandler,
        UpdateApplicationStatusHandler,
        WithdrawApplicationHandler,
        AddApplicationNoteHandler,
        DeleteApplicationNoteHandler,
        SetApplicationStarredHandler,
    ],
    query_handlers=[
        ListMyApplicationsHandler,
        ListApplicationsByJobHandler,
        GetJobStatsHandler,
        GetApplicationStatusHistoryHandler,
        ListApplicationNotesHandler,
    ],
    controllers=[job_application_controller],
    on_startup=_on_startup,
)
