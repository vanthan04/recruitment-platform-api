"""Detection service entrypoint (separate process from the API).

uvicorn --factory app.main_detection:create_detection_app --port 8000 --workers 1
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.common.cqrs.bus import CommandBus, QueryBus
from app.common.di.container import Container
from app.modules.detection.application.ports.detector_port import IDetector
from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.detection_module import detection_module
from app.modules.detection.detection_settings import MB, DetectionSettings, get_detection_settings
from app.modules.detection.infrastructure.models.ultralytics_detector import UltralyticsDetector
from app.modules.detection.presentation.controllers.detection_controller import detection_router
from app.modules.detection.presentation.controllers.health_controller import health_router
from app.modules.detection.presentation.error_handlers import (
    error_body,
    register_detection_error_handlers,
)

logger = logging.getLogger(__name__)

# Multipart framing on top of the largest allowed file.
_REQUEST_OVERHEAD_BYTES = 1 * MB


def build_detection_container(settings: DetectionSettings) -> Container:
    container = Container()
    container.bind_value(DetectionSettings, settings)
    command_bus, query_bus = CommandBus(), QueryBus()
    command_bus.attach(container)
    query_bus.attach(container)
    container.bind_value(CommandBus, command_bus)
    container.bind_value(QueryBus, query_bus)
    detection_module.providers(container)
    query_bus.register(*detection_module.query_handlers)
    return container


def create_detection_app(
    settings: DetectionSettings | None = None, detector: IDetector | None = None
) -> FastAPI:
    """``detector`` is injectable for tests; when omitted the real YOLO model is
    loaded once at startup. A model that fails to load leaves the service up but
    reporting ``unavailable`` (health 503, detection 503) instead of crashing."""
    settings = settings or get_detection_settings()
    settings.assert_secure()

    container = build_detection_container(settings)
    registry = container.resolve(DetectorRegistry)
    registry.set(detector)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not registry.is_loaded:
            real = UltralyticsDetector(settings)
            try:
                await run_in_threadpool(real.load)
                registry.set(real)
            except Exception:
                logger.exception("Detection model failed to load (%s)", settings.model_path)
        yield

    app = FastAPI(
        title="Recruitment Platform Detection Service",
        description="Object detection for interview monitoring. Returns observations only: "
        "it never decides anything about a candidate.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.container = container

    max_request = max(settings.max_image_bytes, settings.max_video_bytes) + _REQUEST_OVERHEAD_BYTES

    @app.middleware("http")
    async def reject_oversized(request: Request, call_next):  # type: ignore[no-untyped-def]
        # Cheap early refusal before the multipart body is parsed/spooled.
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > max_request:
            return JSONResponse(
                status_code=413, content=error_body("REQUEST_TOO_LARGE", "Request body too large")
            )
        return await call_next(request)

    register_detection_error_handlers(app)
    app.include_router(health_router)
    app.include_router(detection_router)
    return app
