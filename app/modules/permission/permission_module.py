from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.permission.application.commands.update_role_permissions_command import (
    UpdateRolePermissionsHandler,
)
from app.modules.permission.application.permissions_service import PermissionsService
from app.modules.permission.application.queries.get_role_permissions_query import (
    GetRolePermissionsHandler,
)
from app.modules.permission.application.queries.get_role_query import GetRoleHandler
from app.modules.permission.application.queries.list_permissions_query import (
    ListPermissionsHandler,
)
from app.modules.permission.application.queries.list_roles_query import ListRolesHandler
from app.modules.permission.domain.repositories.permission_repository import (
    IPermissionRepository,
)
from app.modules.permission.domain.repositories.role_repository import IRoleRepository
from app.modules.permission.infrastructure.persistence.sqlalchemy.permission_sqlalchemy_repository import (  # noqa: E501
    PermissionSqlAlchemyRepository,
)
from app.modules.permission.infrastructure.persistence.sqlalchemy.role_sqlalchemy_repository import (  # noqa: E501
    RoleSqlAlchemyRepository,
)
from app.modules.permission.infrastructure.repositories.permission_infra_repository import (
    PermissionInfraRepository,
)
from app.modules.permission.infrastructure.repositories.role_infra_repository import (
    RoleInfraRepository,
)
from app.modules.permission.presentation.controllers.rbac_admin_controller import (
    rbac_admin_controller,
)


def _providers(container: Container) -> None:
    container.bind(RoleSqlAlchemyRepository)
    container.bind(PermissionSqlAlchemyRepository)
    container.bind(IRoleRepository, RoleInfraRepository)
    container.bind(IPermissionRepository, PermissionInfraRepository)
    # Global in NestJS (@Global) so the permission guard can use it from any module.
    container.bind(PermissionsService)


permission_module = Module(
    name="permission",
    providers=_providers,
    command_handlers=[UpdateRolePermissionsHandler],
    query_handlers=[
        ListRolesHandler,
        GetRoleHandler,
        ListPermissionsHandler,
        GetRolePermissionsHandler,
    ],
    controllers=[rbac_admin_controller],
)
