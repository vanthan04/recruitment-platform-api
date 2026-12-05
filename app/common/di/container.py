"""A small constructor-injection container — the counterpart of NestJS's DI.

Every module's ``module.py`` binds its ports to implementations
(``container.bind(IJobRepository, JobInfraRepository)``, the equivalent of
``{ provide: IJobRepository, useClass: JobInfraRepository }``) and the
container builds each class by reading its ``__init__`` type hints, exactly
like Nest resolves constructor parameters by type.

Everything is a singleton, as in Nest's default scope. That is safe because
nothing here holds per-request state: repositories open their own short
database session per call (see ``common/database``), the same way every
Prisma call ran on its own.
"""

from __future__ import annotations

import inspect
import typing
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")

Factory = Callable[["Container"], Any]


class ContainerError(RuntimeError):
    pass


class Container:
    def __init__(self) -> None:
        self._factories: dict[Any, Factory] = {}
        self._instances: dict[Any, Any] = {}
        self._resolving: list[Any] = []

    # ── registration ────────────────────────────────────────────────────

    def bind(self, key: type[T], implementation: type | None = None) -> None:
        """``useClass``: resolve ``key`` by constructing ``implementation`` (default: ``key``)."""
        impl = implementation or key
        self._factories[key] = lambda c: c.construct(impl)

    def bind_factory(self, key: Any, factory: Factory) -> None:
        """``useFactory``: resolve ``key`` with ``factory(container)``."""
        self._factories[key] = factory

    def bind_value(self, key: Any, value: Any) -> None:
        """``useValue``: resolve ``key`` to an already-built object."""
        self._factories[key] = lambda c: value
        self._instances[key] = value

    def override(self, key: Any, value: Any) -> None:
        """Tests: replace a binding (and any cached instance) with ``value``."""
        self.bind_value(key, value)

    def is_bound(self, key: Any) -> bool:
        return key in self._factories

    # ── resolution ──────────────────────────────────────────────────────

    def resolve(self, key: type[T]) -> T:
        if key in self._instances:
            return self._instances[key]
        factory = self._factories.get(key)
        if factory is None:
            raise ContainerError(f"No provider bound for {_name(key)}")
        if key in self._resolving:
            chain = " -> ".join(_name(k) for k in [*self._resolving, key])
            raise ContainerError(f"Circular dependency: {chain}")
        self._resolving.append(key)
        try:
            instance = factory(self)
        finally:
            self._resolving.pop()
        self._instances[key] = instance
        return instance

    def construct(self, cls: type[T]) -> T:
        """Build ``cls`` by resolving each ``__init__`` parameter from its type hint."""
        init = cls.__init__
        if init is object.__init__:
            return cls()
        try:
            hints = typing.get_type_hints(init)
        except Exception as exc:  # pragma: no cover - a typo in an annotation
            raise ContainerError(f"Cannot read constructor hints of {cls.__name__}: {exc}") from exc
        kwargs: dict[str, Any] = {}
        for name, param in inspect.signature(init).parameters.items():
            if name == "self" or param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            hint = hints.get(name)
            if hint is not None and self.is_bound(hint):
                kwargs[name] = self.resolve(hint)
            elif param.default is not inspect.Parameter.empty:
                continue
            else:
                raise ContainerError(
                    f"Cannot resolve parameter '{name}: {_name(hint)}' of {cls.__name__}"
                )
        return cls(**kwargs)


def _name(key: Any) -> str:
    return getattr(key, "__name__", repr(key))
