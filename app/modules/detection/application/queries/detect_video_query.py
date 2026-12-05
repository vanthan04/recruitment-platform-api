from __future__ import annotations

import asyncio

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.detection.application.ports.media_decoder_port import IMediaDecoderPort
from app.modules.detection.application.services.detection_runner import (
    DetectionContext,
    detect_video,
)
from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.application.services.inference_gate import InferenceGate
from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.domain.entities.detection import VideoDetectionResult
from app.modules.detection.domain.exceptions.detection_exceptions import InvalidMediaException


class DetectVideoQuery(Query[VideoDetectionResult]):
    def __init__(self, data: bytes, suffix: str, sample_interval_ms: int | None) -> None:
        self.data = data
        self.suffix = suffix
        self.sample_interval_ms = sample_interval_ms


@query_handler(DetectVideoQuery)
class DetectVideoHandler(IQueryHandler[DetectVideoQuery, VideoDetectionResult]):
    def __init__(
        self,
        settings: DetectionSettings,
        detectors: DetectorRegistry,
        decoder: IMediaDecoderPort,
        gate: InferenceGate,
    ) -> None:
        self._settings = settings
        self._detectors = detectors
        self._decoder = decoder
        self._gate = gate

    async def execute(self, query: DetectVideoQuery) -> VideoDetectionResult:
        s = self._settings
        ctx = DetectionContext(self._detectors.get(), s.allowed_classes, s.confidence_threshold)
        if not query.data:
            raise InvalidMediaException("EMPTY_FILE", "The uploaded file is empty")
        # Uploaded media is never kept: the decoder drops it when the block exits.
        with self._decoder.open_video(query.data, query.suffix) as source:
            async with self._gate:
                return await asyncio.to_thread(
                    detect_video,
                    ctx,
                    source,
                    query.sample_interval_ms or s.default_video_sample_interval_ms,
                    s.max_video_sampled_frames,
                    s.max_image_dimension,
                )
