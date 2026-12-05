"""The cv module's read side only: no routes yet (see README)."""

from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.cv.domain.repositories.cv_repository import ICvRepository
from app.modules.cv.infrastructure.persistence.sqlalchemy.cv_sqlalchemy_repository import (
    CvSqlAlchemyRepository,
)
from app.modules.cv.infrastructure.repositories.cv_infra_repository import CvInfraRepository


def _providers(container: Container) -> None:
    container.bind(CvSqlAlchemyRepository)
    # Exported: the application module's CvLookupAdapter wraps it.
    container.bind(ICvRepository, CvInfraRepository)


cv_module = Module(name="cv", providers=_providers)
