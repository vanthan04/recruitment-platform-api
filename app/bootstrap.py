"""Builds the API application: the counterpart of ``bootstrap.ts`` + ``AppModule``.

``create_api_app`` wires the shared providers into the DI container, lets
every module in ``API_MODULES`` register its providers/handlers/controllers,
and schedules the modules' cron jobs. Tests build the app the same way and
replace providers with ``app.state.container.override(...)`` before the
first request.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

import socketio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.app_module import API_MODULES
from app.common.config.cors import resolve_cors_options
from app.common.config.logging import configure_logging
from app.common.config.settings import Settings, get_settings
from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.database.database import Database
from app.common.di.container import Container
from app.common.events.event_bus import EventBus
from app.common.filters.exception_handlers import register_exception_handlers
from app.common.middleware.request_context import RequestContextMiddleware
from app.common.module import CronJob, Module
from app.common.realtime.socket_server import create_socket_server
from app.common.redis.redis_client import REDIS_CLIENT, create_redis_client
from app.common.security.jwt_service import JwtService
from app.common.throttling.throttler import (
    InMemoryThrottlerStorage,
    RedisThrottlerStorage,
    Throttler,
)

logger = logging.getLogger("Bootstrap")


def build_container(settings: Settings, modules: list[Module] = API_MODULES) -> Container:
    container = Container()
    container.bind_value(Settings, settings)
    container.bind_value(Container, container)
    container.bind_factory(Database, lambda c: Database(settings.database_url))
    container.bind(JwtService)
    container.bind(EventBus)
    container.bind_value(socketio.AsyncServer, create_socket_server(settings))

    redis = create_redis_client(settings.redis_url, is_production=settings.is_production)
    container.bind_value(REDIS_CLIENT, redis)
    # Redis-backed so limits are shared by every process; per-process memory otherwise.
    storage = RedisThrottlerStorage(redis) if redis else InMemoryThrottlerStorage()
    container.bind_value(Throttler, Throttler(storage, settings.global_throttle_limit))

    command_bus, query_bus = CommandBus(), QueryBus()
    command_bus.attach(container)
    query_bus.attach(container)
    container.bind_value(CommandBus, command_bus)
    container.bind_value(QueryBus, query_bus)

    for module in modules:
        module.providers(container)
        command_bus.register(*module.command_handlers)
        query_bus.register(*module.query_handlers)
    return container


def _cron_runner(container: Container, job: CronJob) -> Callable[[], Awaitable[None]]:
    async def run() -> None:
        # Like @nestjs/schedule: a failing run is logged, never kills the scheduler.
        try:
            await container.resolve(job.job_class).handle()
        except Exception:
            logger.exception("Cron job %s failed", job.name)

    return run


def _build_scheduler(container: Container, modules: list[Module]) -> AsyncIOScheduler:
    # The app runs as a single long-lived process, so in-process cron is enough
    # (the same reason the NestJS API used @nestjs/schedule).
    scheduler = AsyncIOScheduler()
    for module in modules:
        for job in module.cron_jobs:
            scheduler.add_job(
                _cron_runner(container, job),
                CronTrigger(**job.trigger),
                id=job.name,
                coalesce=True,
                max_instances=1,
            )
    return scheduler


def _install_openapi(app: FastAPI, settings: Settings) -> None:
    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title="Job Portal API",
            version="1.0",
            description="The Recruitment Platform Job Portal Backend API documentation",
            routes=app.routes,
        )
        # `.addBearerAuth()`: an Authorize button for the access token.
        schema.setdefault("components", {})["securitySchemes"] = {
            "bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
        }
        schema["security"] = [{"bearer": []}]
        app.openapi_schema = schema
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def create_api_app(
    settings: Settings | None = None,
    *,
    modules: list[Module] = API_MODULES,
    run_scheduler: bool = True,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.is_production, settings.log_level)
    prefix = "/" + settings.api_prefix.strip("/")

    container = build_container(settings, modules)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        for module in modules:
            if module.on_startup is not None:
                result = module.on_startup(container)
                if hasattr(result, "__await__"):
                    await result
        # Gateways are resolved here, after any container overrides, like the
        # listeners above (a socket can't connect before startup completes).
        socket_server = container.resolve(socketio.AsyncServer)
        for module in modules:
            for gateway in module.gateways:
                namespace = container.resolve(gateway)
                if namespace.namespace not in socket_server.namespace_handlers:
                    socket_server.register_namespace(namespace)
        scheduler = _build_scheduler(container, modules) if run_scheduler else None
        if scheduler is not None:
            scheduler.start()
        try:
            yield
        finally:
            # Graceful shutdown (enableShutdownHooks): stop crons, then drop connections.
            if scheduler is not None:
                scheduler.shutdown(wait=False)
            await container.resolve(Database).dispose()
            redis = container.resolve(REDIS_CLIENT)
            if redis is not None:
                await redis.aclose()

    app = FastAPI(
        title="Job Portal API",
        version="1.0",
        lifespan=lifespan,
        docs_url=f"{prefix}/docs",
        openapi_url=f"{prefix}/docs-json",
        redoc_url=None,
    )
    app.state.container = container
    app.state.settings = settings
    _install_openapi(app, settings)

    register_exception_handlers(app)
    for module in modules:
        for controller in module.controllers:
            app.include_router(controller.router, prefix=prefix)

    # Added first = inner: the request context (id, access log, security
    # headers, last-resort error envelope) runs inside CORS, so even error
    # responses it produces get the CORS headers.
    app.add_middleware(
        RequestContextMiddleware,
        healthcheck_path=f"{prefix}/healthcheck",
        docs_prefix=f"{prefix}/docs",
    )
    cors = resolve_cors_options(settings.cors_origin)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors.origins or [],
        # Unset CORS_ORIGIN reflects any origin (dev only; production requires it).
        allow_origin_regex=None if cors.origins else ".*",
        allow_credentials=cors.credentials,
        allow_methods=["GET", "HEAD", "PUT", "PATCH", "POST", "DELETE"],
        allow_headers=["*"],
    )
    return app


def with_realtime(app: FastAPI) -> socketio.ASGIApp:
    """The REST app behind the Socket.IO server: ``/socket.io/`` goes to the
    gateways, everything else (and the lifespan) to FastAPI — one port, one
    process, as the NestJS API served both."""
    return socketio.ASGIApp(app.state.container.resolve(socketio.AsyncServer), other_asgi_app=app)
