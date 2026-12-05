from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.user.application.commands.admin_update_user_status_command import (
    AdminUpdateUserStatusHandler,
)
from app.modules.user.application.commands.update_profile_command import UpdateProfileHandler
from app.modules.user.application.ports.session_revocation_port import ISessionRevocationPort
from app.modules.user.application.queries.admin_list_users_query import AdminListUsersHandler
from app.modules.user.application.queries.get_my_profile_query import GetMyProfileHandler
from app.modules.user.domain.repositories.user_repository import IUserRepository
from app.modules.user.infrastructure.adapters.session_revocation_adapter import (
    SessionRevocationAdapter,
)
from app.modules.user.infrastructure.persistence.sqlalchemy.user_sqlalchemy_repository import (
    UserSqlAlchemyRepository,
)
from app.modules.user.presentation.controllers.user_admin_controller import (
    user_admin_controller,
)
from app.modules.user.presentation.controllers.user_controller import user_controller


def _providers(container: Container) -> None:
    # Exported in NestJS: other modules' adapters wrap IUserRepository.
    container.bind(IUserRepository, UserSqlAlchemyRepository)
    container.bind(ISessionRevocationPort, SessionRevocationAdapter)


user_module = Module(
    name="user",
    providers=_providers,
    command_handlers=[UpdateProfileHandler, AdminUpdateUserStatusHandler],
    query_handlers=[GetMyProfileHandler, AdminListUsersHandler],
    controllers=[user_controller, user_admin_controller],
)
