from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.events.event_bus import EventBus
from app.modules.user.application.events.user_session_revoked_event import (
    USER_SESSION_REVOKED_EVENT,
    UserSessionRevokedEvent,
)
from app.modules.user.application.ports.session_revocation_port import ISessionRevocationPort
from app.modules.user.domain.exceptions.user_exceptions import (
    CannotModifyOwnAccountException,
    CannotRemoveLastAdminException,
    UserNotFoundException,
)
from app.modules.user.domain.repositories.user_repository import IUserRepository, UserPatch


@dataclass
class AdminUpdateUserInput:
    status: UserStatus | None = None
    role: UserRole | None = None


@dataclass
class AdminUpdateUserStatusResult:
    message: str


class AdminUpdateUserStatusCommand(Command[AdminUpdateUserStatusResult]):
    def __init__(self, acting_admin_id: str, user_id: str, input: AdminUpdateUserInput) -> None:
        self.acting_admin_id = acting_admin_id
        self.user_id = user_id
        self.input = input


@command_handler(AdminUpdateUserStatusCommand)
class AdminUpdateUserStatusHandler(
    ICommandHandler[AdminUpdateUserStatusCommand, AdminUpdateUserStatusResult]
):
    def __init__(
        self,
        user_repository: IUserRepository,
        session_revocation: ISessionRevocationPort,
        event_bus: EventBus,
    ) -> None:
        self._users = user_repository
        self._session_revocation = session_revocation
        self._events = event_bus

    async def execute(self, command: AdminUpdateUserStatusCommand) -> AdminUpdateUserStatusResult:
        input = command.input
        user = await self._users.find_by_id(command.user_id)
        if user is None:
            raise UserNotFoundException(command.user_id)

        # An admin blocking/demoting themselves can strand the platform with no
        # one left who can reach this endpoint to undo it.
        is_self_block = bool(input.status) and input.status != UserStatus.ACTIVE
        is_self_demote = bool(input.role) and input.role != user.role
        if command.user_id == command.acting_admin_id and (is_self_block or is_self_demote):
            raise CannotModifyOwnAccountException()

        is_removing_admin_access = user.role == UserRole.ADMIN and (
            (bool(input.status) and input.status != UserStatus.ACTIVE)
            or (bool(input.role) and input.role != UserRole.ADMIN)
        )
        if is_removing_admin_access and await self._users.count_active_admins() <= 1:
            raise CannotRemoveLastAdminException()

        is_role_changing = bool(input.role) and input.role != user.role

        if input.status:
            user.change_status(input.status)
        if input.role:
            user.change_role(input.role)

        await self._users.save(UserPatch.from_user(user))

        # Role is embedded in the JWT and not re-derived per request: a stale
        # token would keep acting under the old role until it expires.
        if input.status == UserStatus.BLOCKED or is_role_changing:
            await self._session_revocation.revoke_all_for_user(command.user_id)
            self._events.emit(USER_SESSION_REVOKED_EVENT, UserSessionRevokedEvent(command.user_id))

        return AdminUpdateUserStatusResult(message="User status updated successfully")
