from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.presentation.dtos.detection_dtos import Envelope, HealthDto

health_router = APIRouter(tags=["health"])


@health_router.get("/health", response_model=Envelope[HealthDto])
async def health(request: Request) -> JSONResponse:
    """Unauthenticated on purpose (platform health checks). Reveals only whether
    the model is up."""
    loaded = request.app.state.container.resolve(DetectorRegistry).is_loaded
    body = Envelope[HealthDto](
        data=HealthDto(status="ok" if loaded else "unavailable", model_loaded=loaded)
    )
    return JSONResponse(status_code=200 if loaded else 503, content=body.model_dump(by_alias=True))
