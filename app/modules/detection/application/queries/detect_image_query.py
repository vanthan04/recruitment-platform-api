from __future__ import annotations

import asyncio

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.detection.application.ports.media_decoder_port import IMediaDecoderPort
from app.modules.detection.application.services.detection_runner import (
    DetectionContext,
    detect_image,
)
from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.application.services.inference_gate import InferenceGate
from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.domain.entities.detection import ImageDetectionResult


class DetectImageQuery(Query[ImageDetectionResult]):
    """One image (``/detect/image``) or one sampled webcam frame (``/detect/frame``,
    same contract with a tighter ``max_bytes``)."""

    def __init__(self, data: bytes, max_bytes: int) -> None:
        self.data = data
        self.max_bytes = max_bytes


@query_handler(DetectImageQuery)
class DetectImageHandler(IQueryHandler[DetectImageQuery, ImageDetectionResult]):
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

    async def execute(self, query: DetectImageQuery) -> ImageDetectionResult:
        s = self._settings
        ctx = DetectionContext(self._detectors.get(), s.allowed_classes, s.confidence_threshold)
        image = self._decoder.decode_image(query.data, query.max_bytes, s.max_image_dimension)
        async with self._gate:
            # CPU-bound: keep it off the event loop so /health stays responsive.
            return await asyncio.to_thread(detect_image, ctx, image)
