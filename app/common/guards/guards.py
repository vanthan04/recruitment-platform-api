"""Request guards as FastAPI dependencies (ports of ThrottlerGuard, JwtAuthGuard, PermissionGuard).

Flow per request, same order as the NestJS app:
``throttle -> JWT (unless public) -> permissions``. They run before the
request body is validated, so an unauthenticated request with a bad body
still gets 401, as it did with Nest guards running before pipes.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Annotated, Any

from fastapi import Depends, Request

from app.common.config.settings import Settings
from app.common.enums.permission import Permission
from app.common.exceptions.http_exception import ForbiddenException, UnauthorizedException
from app.common.security.jwt_service import InvalidTokenError, JwtService
from app.common.throttling.throttler import Throttler
from app.common.types.authenticated_user import AuthenticatedUser


def resolve(request: Request, key: Any) -> Any:
    return request.app.state.container.resolve(key)


def Inject(key: Any) -> Any:  # noqa: N802 - reads like Nest's constructor injection
    """``Depends`` that resolves ``key`` from the DI container."""

    def _dependency(request: Request) -> Any:
        return resolve(request, key)

    return Depends(_dependency)


ThrottleLimit = int | Callable[[Settings], int] | None
"""A fixed limit, or one read from settings at request time (e.g. AUTH_THROTTLE_LIMIT)."""


def throttle_guard(route_key: str, limit: ThrottleLimit):
    async def _guard(request: Request) -> None:
        throttler: Throttler = resolve(request, Throttler)
        tracker = request.client.host if request.client else "unknown"
        resolved = limit(resolve(request, Settings)) if callable(limit) else limit
        await throttler.hit(route_key, tracker, resolved)

    return _guard


async def jwt_auth_guard(request: Request) -> None:
    """Bearer access token -> ``request.state.user``; anything else is a plain 401."""
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedException()
    settings: Settings = resolve(request, Settings)
    try:
        payload = resolve(request, JwtService).verify(token.strip(), secret=settings.jwt_secret)
    except InvalidTokenError:
        raise UnauthorizedException() from None
    request.state.user = AuthenticatedUser(id=payload.sub, email=payload.email, role=payload.role)


def permission_guard(required: Sequence[Permission]):
    """Whether the user's role grants ``required`` is read from role_permissions
    (cached briefly by PermissionsService), never from a hard-coded map."""

    async def _guard(request: Request) -> None:
        from app.modules.permission.application.permissions_service import PermissionsService

        user: AuthenticatedUser | None = getattr(request.state, "user", None)
        if user is None:
            raise UnauthorizedException()
        granted = await resolve(request, PermissionsService).get_permissions_for_role(user.role)
        if not all(p.value in granted for p in required):
            raise ForbiddenException("You do not have permission to perform this action")

    return _guard


def get_me(request: Request) -> AuthenticatedUser:
    """``@GetMe()`` — the authenticated user."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise UnauthorizedException()
    return user


CurrentUser = Annotated[AuthenticatedUser, Depends(get_me)]
