from __future__ import annotations

from app.common.di.container import Container
from app.common.module import CronJob, Module
from app.modules.job_alert.application.commands.create_saved_search_command import (
    CreateSavedSearchHandler,
)
from app.modules.job_alert.application.commands.delete_saved_search_command import (
    DeleteSavedSearchHandler,
)
from app.modules.job_alert.application.commands.send_job_alert_digests_command import (
    SendJobAlertDigestsHandler,
)
from app.modules.job_alert.application.jobs.job_alert_digest_cron import (
    JOB_ALERT_DIGEST_TRIGGER,
    JobAlertDigestCron,
)
from app.modules.job_alert.application.ports.category_lookup_port import (
    IJobAlertCategoryLookupPort,
)
from app.modules.job_alert.application.ports.job_search_port import IJobAlertJobSearchPort
from app.modules.job_alert.application.ports.mail_port import IJobAlertMailPort
from app.modules.job_alert.application.ports.user_lookup_port import IJobAlertUserLookupPort
from app.modules.job_alert.application.queries.list_my_saved_searches_query import (
    ListMySavedSearchesHandler,
)
from app.modules.job_alert.domain.repositories.saved_search_repository import (
    ISavedSearchRepository,
)
from app.modules.job_alert.infrastructure.adapters.category_lookup_adapter import (
    JobAlertCategoryLookupAdapter,
)
from app.modules.job_alert.infrastructure.adapters.job_search_adapter import (
    JobAlertJobSearchAdapter,
)
from app.modules.job_alert.infrastructure.adapters.mail_adapter import JobAlertMailAdapter
from app.modules.job_alert.infrastructure.adapters.user_lookup_adapter import (
    JobAlertUserLookupAdapter,
)
from app.modules.job_alert.infrastructure.persistence.sqlalchemy.saved_search_sqlalchemy_repository import (  # noqa: E501
    SavedSearchSqlAlchemyRepository,
)
from app.modules.job_alert.presentation.controllers.saved_search_controller import (
    saved_search_controller,
)


def _providers(container: Container) -> None:
    container.bind(ISavedSearchRepository, SavedSearchSqlAlchemyRepository)
    container.bind(IJobAlertCategoryLookupPort, JobAlertCategoryLookupAdapter)
    container.bind(IJobAlertJobSearchPort, JobAlertJobSearchAdapter)
    container.bind(IJobAlertUserLookupPort, JobAlertUserLookupAdapter)
    container.bind(IJobAlertMailPort, JobAlertMailAdapter)
    container.bind(JobAlertDigestCron)


job_alert_module = Module(
    name="job-alert",
    providers=_providers,
    command_handlers=[
        CreateSavedSearchHandler,
        DeleteSavedSearchHandler,
        SendJobAlertDigestsHandler,
    ],
    query_handlers=[ListMySavedSearchesHandler],
    controllers=[saved_search_controller],
    cron_jobs=[CronJob("job-alert-digest", JobAlertDigestCron, JOB_ALERT_DIGEST_TRIGGER)],
)
