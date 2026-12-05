from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.skill.application.commands.create_skill_command import (
    CreateSkillHandler,
)
from app.modules.skill.application.commands.delete_skill_command import (
    DeleteSkillHandler,
)
from app.modules.skill.application.commands.update_skill_command import (
    UpdateSkillHandler,
)
from app.modules.skill.application.queries.list_skills_query import (
    ListSkillsHandler,
)
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository
from app.modules.skill.infrastructure.persistence.sqlalchemy.skill_sqlalchemy_repository import (  # noqa: E501
    SkillSqlAlchemyRepository,
)
from app.modules.skill.presentation.controllers.skill_controller import (
    skill_controller,
)


def _providers(container: Container) -> None:
    # Exported: the job module's SkillLookupAdapter wraps it.
    container.bind(ISkillRepository, SkillSqlAlchemyRepository)


skill_module = Module(
    name="skill",
    providers=_providers,
    command_handlers=[CreateSkillHandler, UpdateSkillHandler, DeleteSkillHandler],
    query_handlers=[ListSkillsHandler],
    controllers=[skill_controller],
)
