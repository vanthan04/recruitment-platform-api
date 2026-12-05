from __future__ import annotations

from app.common.di.container import Container
from app.common.module import Module
from app.modules.detection.application.ports.media_decoder_port import IMediaDecoderPort
from app.modules.detection.application.queries.detect_image_query import DetectImageHandler
from app.modules.detection.application.queries.detect_video_query import DetectVideoHandler
from app.modules.detection.application.queries.get_model_info_query import GetModelInfoHandler
from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.application.services.inference_gate import InferenceGate
from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.infrastructure.media.opencv_media_decoder import OpenCvMediaDecoder


def _providers(container: Container) -> None:
    container.bind(DetectorRegistry)
    container.bind(IMediaDecoderPort, OpenCvMediaDecoder)
    container.bind_factory(
        InferenceGate,
        lambda c: InferenceGate(c.resolve(DetectionSettings).max_pending_inferences),
    )


# Runs in its own process (app/main_detection.py), never inside the API app:
# the model is CPU-heavy and must not share the API's event loop or memory.
detection_module = Module(
    name="detection",
    providers=_providers,
    query_handlers=[DetectImageHandler, DetectVideoHandler, GetModelInfoHandler],
)
