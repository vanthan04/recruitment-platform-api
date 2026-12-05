"""``Controller`` — the counterpart of a NestJS ``@Controller`` class with its decorators.

    controller = Controller("/jobs", tags=["jobs"])

    @controller.post("", permissions=[Permission.JOB_CREATE], summary="Create a job")
    async def create(me: CurrentUser, dto: CreateJobDto, bus: CommandBus = Inject(CommandBus)):
        return ApiResponse.ok(await bus.execute(CreateJobCommand(me.id, dto)), "Job created")

Per route:
- every route is authenticated unless ``public=True`` (``@Public()``; JWT guard is global),
- ``permissions=[...]`` is ``@RequirePermissions(...)``,
- ``throttle=n`` is ``@Throttle({ default: { limit: n } })`` (``n`` may be a ``Settings -> int``
  callable), otherwise the global limit applies,
- the status code defaults to Nest's: 201 for POST, 200 otherwise (``@HttpCode`` to override),
- returning ``ApiResponse.ok(...)`` produces the standard envelope.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Sequence
from typing import Any

from fastapi import APIRouter, Depends

from app.common.dtos.api_response import ApiJSONResponse, ResponseDto
from app.common.enums.permission import Permission
from app.common.guards.guards import (
    ThrottleLimit,
    jwt_auth_guard,
    permission_guard,
    throttle_guard,
)


class Controller:
    def __init__(
        self,
        prefix: str,
        *,
        tags: list[str],
        public: bool = False,
        permissions: Sequence[Permission] | None = None,
    ) -> None:
        self.prefix = prefix
        self.router = APIRouter(prefix=prefix, tags=tags)
        self._public = public
        self._permissions = list(permissions or [])

    def get(self, path: str, **options: Any):
        return self._route("GET", path, **options)

    def post(self, path: str, **options: Any):
        return self._route("POST", path, **options)

    def put(self, path: str, **options: Any):
        return self._route("PUT", path, **options)

    def patch(self, path: str, **options: Any):
        return self._route("PATCH", path, **options)

    def delete(self, path: str, **options: Any):
        return self._route("DELETE", path, **options)

    def _route(
        self,
        method: str,
        path: str,
        *,
        public: bool | None = None,
        permissions: Sequence[Permission] | None = None,
        throttle: ThrottleLimit = None,
        status_code: int | None = None,
        summary: str | None = None,
        include_in_schema: bool = True,
    ):
        is_public = self._public if public is None else public
        # Method-level @RequirePermissions overrides the class-level one (getAllAndOverride).
        required = list(permissions) if permissions is not None else self._permissions
        status = status_code or (201 if method == "POST" else 200)

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            dependencies = [Depends(throttle_guard(f"{method}:{self.prefix}{path}", throttle))]
            if not is_public:
                dependencies.append(Depends(jwt_auth_guard))
            if required:
                dependencies.append(Depends(permission_guard(required)))
            self.router.add_api_route(
                path,
                _wrap_response(fn, status),
                methods=[method],
                dependencies=dependencies,
                status_code=status,
                summary=summary,
                response_class=ApiJSONResponse,
                include_in_schema=include_in_schema,
            )
            return fn

        return decorator


def _wrap_response(fn: Callable[..., Any], status_code: int) -> Callable[..., Any]:
    """Turns a returned ``ResponseDto`` into the JSON envelope with the route's status."""

    @functools.wraps(fn)
    async def endpoint(*args: Any, **kwargs: Any) -> Any:
        result = await fn(*args, **kwargs)
        if isinstance(result, ResponseDto):
            return ApiJSONResponse(result, status_code=status_code)
        return result

    # FastAPI reads parameters from the signature; evaluate string annotations
    # against the controller's own module so `from __future__ import annotations` works there too.
    endpoint.__signature__ = inspect.signature(fn, eval_str=True)  # type: ignore[attr-defined]
    return endpoint
