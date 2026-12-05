from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile

from app.common.cqrs.bus import QueryBus
from app.modules.detection.application.queries.detect_image_query import DetectImageQuery
from app.modules.detection.application.queries.detect_video_query import DetectVideoQuery
from app.modules.detection.application.queries.get_model_info_query import GetModelInfoQuery
from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.domain.exceptions.detection_exceptions import (
    MediaTooLargeException,
    UnsupportedMediaTypeException,
)
from app.modules.detection.presentation.dtos.detection_dtos import (
    Envelope,
    ImageDetectionDto,
    ModelInfoDto,
    VideoDetectionDto,
)
from app.modules.detection.presentation.guards.service_token_guard import require_service_token

IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
VIDEO_CONTENT_TYPES = {"video/mp4", "video/webm", "video/quicktime", "video/x-msvideo"}

detection_router = APIRouter(dependencies=[Depends(require_service_token)])


def _settings(request: Request) -> DetectionSettings:
    return request.app.state.container.resolve(DetectionSettings)


def _query_bus(request: Request) -> QueryBus:
    return request.app.state.container.resolve(QueryBus)


def check_content_type(content_type: str | None, allowed: set[str]) -> None:
    base = (content_type or "").split(";")[0].strip().lower()
    if base not in allowed:
        raise UnsupportedMediaTypeException(
            "UNSUPPORTED_MEDIA_TYPE",
            f"Unsupported media type '{base or 'none'}'; expected one of {sorted(allowed)}",
        )


async def _read_capped(file: UploadFile, max_bytes: int) -> bytes:
    # Read one byte past the cap: enough to know it is too big without loading more.
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise MediaTooLargeException("FILE_TOO_LARGE", f"File exceeds {max_bytes} bytes")
    return data


async def _detect_upload(request: Request, file: UploadFile, max_bytes: int) -> ImageDetectionDto:
    check_content_type(file.content_type, IMAGE_CONTENT_TYPES)
    data = await _read_capped(file, max_bytes)
    result = await _query_bus(request).execute(DetectImageQuery(data, max_bytes))
    return ImageDetectionDto.from_domain(result)


@detection_router.get("/models", response_model=Envelope[ModelInfoDto], tags=["models"])
async def models(request: Request) -> Envelope[ModelInfoDto]:
    info = await _query_bus(request).execute(GetModelInfoQuery())
    return Envelope[ModelInfoDto](data=ModelInfoDto.from_domain(info))


@detection_router.post(
    "/detect/image", response_model=Envelope[ImageDetectionDto], tags=["detection"]
)
async def detect_image_endpoint(
    request: Request, file: UploadFile = File(...)
) -> Envelope[ImageDetectionDto]:
    """Detect objects in an uploaded JPEG/PNG/WebP image."""
    result = await _detect_upload(request, file, _settings(request).max_image_bytes)
    return Envelope[ImageDetectionDto](data=result)


@detection_router.post(
    "/detect/frame", response_model=Envelope[ImageDetectionDto], tags=["detection"]
)
async def detect_frame_endpoint(
    request: Request, file: UploadFile = File(...)
) -> Envelope[ImageDetectionDto]:
    """One sampled webcam frame: same contract as /detect/image, tighter size limit."""
    result = await _detect_upload(request, file, _settings(request).max_frame_bytes)
    return Envelope[ImageDetectionDto](data=result)


@detection_router.post(
    "/detect/video", response_model=Envelope[VideoDetectionDto], tags=["detection"]
)
async def detect_video_endpoint(
    request: Request,
    file: UploadFile = File(...),
    sample_interval_ms: int | None = Query(None, alias="sampleIntervalMs", ge=100, le=60_000),
) -> Envelope[VideoDetectionDto]:
    """Offline experiments: detect on one frame every ``sampleIntervalMs`` of a video file."""
    check_content_type(file.content_type, VIDEO_CONTENT_TYPES)
    data = await _read_capped(file, _settings(request).max_video_bytes)
    suffix = Path(file.filename or "").suffix[:8] or ".mp4"
    result = await _query_bus(request).execute(DetectVideoQuery(data, suffix, sample_interval_ms))
    return Envelope[VideoDetectionDto](data=VideoDetectionDto.from_domain(result))
