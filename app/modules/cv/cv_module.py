from __future__ import annotations

from app.common.di.container import Container
from app.common.module import CronJob, Module
from app.modules.cv.application.commands.create_cv_command import CreateCvHandler
from app.modules.cv.application.commands.delete_cv_command import DeleteCvHandler
from app.modules.cv.application.commands.publish_cv_command import PublishCvHandler
from app.modules.cv.application.commands.purge_deleted_cvs_command import PurgeDeletedCvsHandler
from app.modules.cv.application.commands.update_cv_command import UpdateCvHandler
from app.modules.cv.application.jobs.purge_deleted_cvs_cron import (
    PURGE_DELETED_CVS_TRIGGER,
    PurgeDeletedCvsCron,
)
from app.modules.cv.application.ports.cv_storage_port import ICvStoragePort
from app.modules.cv.application.queries.download_cv_query import DownloadCvHandler
from app.modules.cv.application.queries.get_cv_query import GetCvHandler
from app.modules.cv.application.queries.list_my_cvs_query import ListMyCvsHandler
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.infrastructure.adapters.cv_storage_adapter import CvStorageAdapter
from app.modules.cv.infrastructure.persistence.sqlalchemy.cv_sqlalchemy_repository import (
    CvSqlAlchemyRepository,
)
from app.modules.cv.infrastructure.repositories.cv_infra_repository import CvInfraRepository
from app.modules.cv.presentation.controllers.cv_controller import cv_controller


def _providers(container: Container) -> None:
    container.bind(CvSqlAlchemyRepository)
    # Both exported: the application module's CvLookupAdapter wraps the
    # repository, the ai module reads CV files through the storage port.
    container.bind(ICvRepository, CvInfraRepository)
    container.bind(ICvStoragePort, CvStorageAdapter)
    container.bind(PurgeDeletedCvsCron)


cv_module = Module(
    name="cv",
    providers=_providers,
    command_handlers=[
        CreateCvHandler,
        UpdateCvHandler,
        DeleteCvHandler,
        PublishCvHandler,
        PurgeDeletedCvsHandler,
    ],
    query_handlers=[GetCvHandler, ListMyCvsHandler, DownloadCvHandler],
    controllers=[cv_controller],
    cron_jobs=[CronJob("purge-deleted-cvs", PurgeDeletedCvsCron, PURGE_DELETED_CVS_TRIGGER)],
)
