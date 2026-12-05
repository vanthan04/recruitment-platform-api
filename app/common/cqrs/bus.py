"""Command/Query buses — the counterpart of ``@nestjs/cqrs``.

Same shape as the NestJS code: every write is a ``Command`` and every read a
``Query``, each with exactly one handler class, and controllers only ever
dispatch through ``CommandBus.execute`` / ``QueryBus.execute``.

    class CloseJobCommand(Command[JobResponseDto]):
        def __init__(self, recruiter_id: str, job_id: str) -> None: ...

    @command_handler(CloseJobCommand)
    class CloseJobHandler(ICommandHandler[CloseJobCommand, JobResponseDto]):
        def __init__(self, job_repository: IJobRepository) -> None: ...
        async def execute(self, command: CloseJobCommand) -> JobResponseDto: ...

Handlers are built by the DI container, so their constructor dependencies are
resolved by type exactly like a Nest ``@CommandHandler``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    from app.common.di.container import Container

R = TypeVar("R")
C = TypeVar("C", bound="Command[Any]")
Q = TypeVar("Q", bound="Query[Any]")


class Command(Generic[R]):  # noqa: B024 - marker base, like Nest's Command<T>
    """Base class of every command; ``R`` is what its handler returns."""


class Query(Generic[R]):  # noqa: B024 - marker base, like Nest's Query<T>
    """Base class of every query; ``R`` is what its handler returns."""


class ICommandHandler(ABC, Generic[C, R]):
    @abstractmethod
    async def execute(self, command: C) -> R: ...


class IQueryHandler(ABC, Generic[Q, R]):
    @abstractmethod
    async def execute(self, query: Q) -> R: ...


_HANDLES_ATTR = "__cqrs_handles__"


def command_handler(command_type: type[Command[Any]]):
    """``@CommandHandler(XCommand)``."""

    def decorator(cls: type) -> type:
        setattr(cls, _HANDLES_ATTR, command_type)
        return cls

    return decorator


def query_handler(query_type: type[Query[Any]]):
    """``@QueryHandler(XQuery)``."""

    def decorator(cls: type) -> type:
        setattr(cls, _HANDLES_ATTR, query_type)
        return cls

    return decorator


class HandlerNotFoundError(RuntimeError):
    pass


class _Bus:
    _kind = "handler"

    def __init__(self) -> None:
        self._handler_classes: dict[type, type] = {}
        self._container: Container | None = None

    def attach(self, container: Container) -> None:
        self._container = container

    def register(self, *handler_classes: type) -> None:
        """Equivalent of listing the handler classes in a Nest module's providers."""
        for cls in handler_classes:
            message_type = getattr(cls, _HANDLES_ATTR, None)
            if message_type is None:
                raise TypeError(f"{cls.__name__} is not decorated as a {self._kind}")
            if message_type in self._handler_classes:
                raise TypeError(f"{message_type.__name__} already has a {self._kind}")
            self._handler_classes[message_type] = cls
            if self._container is not None:
                self._container.bind(cls)

    async def _dispatch(self, message: Any) -> Any:
        handler_cls = self._handler_classes.get(type(message))
        if handler_cls is None or self._container is None:
            raise HandlerNotFoundError(f"No {self._kind} registered for {type(message).__name__}")
        handler = self._container.resolve(handler_cls)
        return await handler.execute(message)


class CommandBus(_Bus):
    _kind = "command handler"

    async def execute(self, command: Command[R]) -> R:
        return await self._dispatch(command)


class QueryBus(_Bus):
    _kind = "query handler"

    async def execute(self, query: Query[R]) -> R:
        return await self._dispatch(query)
