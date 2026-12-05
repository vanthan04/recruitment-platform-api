"""``Module`` — the counterpart of a NestJS ``@Module({...})``.

    job_module = Module(
        name="job",
        providers=_providers,              # binds ports -> implementations
        command_handlers=[CreateJobHandler, ...],
        query_handlers=[GetJobHandler, ...],
        controllers=[job_controller],
        cron_jobs=[CronJob("close-expired-jobs", CloseExpiredJobsCron, hour="*", minute=0)],
    )

``gateways`` are the module's Socket.IO namespaces (``@WebSocketGateway``
classes, see ``common/realtime/gateway.py``), registered on the shared server
at startup. ``app_module.py`` lists the modules, like ``AppModule.imports``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.common.controller import Controller
from app.common.di.container import Container


@dataclass(frozen=True)
class CronJob:
    """A ``@Cron(...)`` trigger: ``job_class`` is resolved from the container and its
    ``handle()`` is called on the schedule (APScheduler cron fields, server local time)."""

    name: str
    job_class: type
    trigger: dict[str, Any]


@dataclass
class Module:
    name: str
    providers: Callable[[Container], None] = lambda container: None
    command_handlers: list[type] = field(default_factory=list)
    query_handlers: list[type] = field(default_factory=list)
    controllers: list[Controller] = field(default_factory=list)
    cron_jobs: list[CronJob] = field(default_factory=list)
    gateways: list[type] = field(default_factory=list)
    on_startup: Callable[[Container], Any] | None = None
