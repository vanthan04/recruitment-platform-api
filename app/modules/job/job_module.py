from __future__ import annotations

from app.common.di.container import Container
from app.common.module import CronJob, Module
from app.modules.job.application.commands.close_expired_jobs_command import (
    CloseExpiredJobsHandler,
)
from app.modules.job.application.commands.close_job_command import CloseJobHandler
from app.modules.job.application.commands.create_job_command import CreateJobHandler
from app.modules.job.application.commands.delete_job_command import DeleteJobHandler
from app.modules.job.application.commands.reopen_job_command import ReopenJobHandler
from app.modules.job.application.commands.update_job_command import UpdateJobHandler
from app.modules.job.application.jobs.close_expired_jobs_cron import (
    CLOSE_EXPIRED_JOBS_TRIGGER,
    CloseExpiredJobsCron,
)
from app.modules.job.application.ports.category_lookup_port import ICategoryLookupPort
from app.modules.job.application.ports.company_lookup_port import ICompanyLookupPort
from app.modules.job.application.ports.skill_lookup_port import ISkillLookupPort
from app.modules.job.application.ports.user_lookup_port import IUserLookupPort
from app.modules.job.application.queries.get_job_query import GetJobHandler
from app.modules.job.application.queries.list_jobs_query import ListJobsHandler
from app.modules.job.application.queries.list_my_jobs_query import ListMyJobsHandler
from app.modules.job.domain.repositories.job_repository import IJobRepository
from app.modules.job.infrastructure.adapters.category_lookup_adapter import CategoryLookupAdapter
from app.modules.job.infrastructure.adapters.company_lookup_adapter import CompanyLookupAdapter
from app.modules.job.infrastructure.adapters.skill_lookup_adapter import SkillLookupAdapter
from app.modules.job.infrastructure.adapters.user_lookup_adapter import UserLookupAdapter
from app.modules.job.infrastructure.persistence.sqlalchemy.job_sqlalchemy_repository import (
    JobSqlAlchemyRepository,
)
from app.modules.job.infrastructure.repositories.job_infra_repository import JobInfraRepository
from app.modules.job.presentation.controllers.job_controller import job_controller


def _providers(container: Container) -> None:
    container.bind(JobSqlAlchemyRepository)
    container.bind(IJobRepository, JobInfraRepository)  # exported (applications etc.)
    container.bind(IUserLookupPort, UserLookupAdapter)
    container.bind(ICategoryLookupPort, CategoryLookupAdapter)
    container.bind(ICompanyLookupPort, CompanyLookupAdapter)
    container.bind(ISkillLookupPort, SkillLookupAdapter)
    container.bind(CloseExpiredJobsCron)


job_module = Module(
    name="job",
    providers=_providers,
    command_handlers=[
        CreateJobHandler,
        UpdateJobHandler,
        DeleteJobHandler,
        CloseJobHandler,
        ReopenJobHandler,
        CloseExpiredJobsHandler,
    ],
    query_handlers=[GetJobHandler, ListJobsHandler, ListMyJobsHandler],
    controllers=[job_controller],
    cron_jobs=[CronJob("close-expired-jobs", CloseExpiredJobsCron, CLOSE_EXPIRED_JOBS_TRIGGER)],
)
