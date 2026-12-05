from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository
from app.modules.skill.infrastructure.persistence.sqlalchemy.skill_sqlalchemy_repository import (
    SkillSqlAlchemyRepository,
)


def _providers(container: Container) -> None:
    # Only the repository read by the job lookup adapter is ported so far; the
    # skill endpoints still run on the NestJS backend.
    container.bind(ISkillRepository, SkillSqlAlchemyRepository)


skill_module = Module(name="skill", providers=_providers)
