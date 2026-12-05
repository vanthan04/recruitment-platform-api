from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.common.enums.user_status import UserStatus
from app.common.security.passwords import compare_password, hash_password_sync
from app.modules.auth.application.ports.auth_user_repository_port import (
    AuthUserRecord,
    IAuthUserRepositoryPort,
)
from app.modules.auth.application.ports.login_attempt_tracker_port import (
    ILoginAttemptTrackerPort,
)
from app.modules.auth.domain.exceptions.auth_exceptions import (
    AccountBlockedException,
    AccountLockedException,
    EmailNotVerifiedException,
    InvalidCredentialsException,
)

# Precomputed once at import so a lookup miss (unknown email, or a social-only
# account with no password) still pays a real bcrypt compare. Otherwise the
# latency gap versus a wrong-password attempt on a real account leaks which
# emails are registered.
DUMMY_PASSWORD_HASH = hash_password_sync("no-such-account-timing-guard")


@dataclass(frozen=True)
class LoginInput:
    email: str
    password: str


class LoginQuery(Query[AuthUserRecord]):
    def __init__(self, input: LoginInput) -> None:
        self.input = input


@query_handler(LoginQuery)
class LoginHandler(IQueryHandler[LoginQuery, AuthUserRecord]):
    def __init__(
        self,
        user_repository: IAuthUserRepositoryPort,
        login_attempt_tracker: ILoginAttemptTrackerPort,
    ) -> None:
        self._users = user_repository
        self._attempts = login_attempt_tracker

    async def execute(self, query: LoginQuery) -> AuthUserRecord:
        dto = query.input
        if await self._attempts.is_locked(dto.email):
            raise AccountLockedException()

        user = await self._users.find_by_email(dto.email)

        is_match = await compare_password(
            dto.password, (user.password if user else None) or DUMMY_PASSWORD_HASH
        )
        if user is None or not user.password or not is_match:
            await self._attempts.register_failure(dto.email)
            raise InvalidCredentialsException()

        await self._attempts.reset_on_success(dto.email)

        if user.status == UserStatus.BLOCKED:
            raise AccountBlockedException()
        if user.status == UserStatus.PENDING:
            raise EmailNotVerifiedException()

        return user
