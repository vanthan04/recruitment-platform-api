from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import IQueryHandler, Query, query_handler
from app.modules.detection.application.services.detector_registry import DetectorRegistry
from app.modules.detection.detection_settings import DetectionSettings


@dataclass(frozen=True)
class ModelInfo:
    name: str
    task: str
    device: str
    image_size: int
    confidence_threshold: float
    iou_threshold: float
    classes: dict[int, str]  # every class the loaded model knows, by id
    returned_classes: list[str]  # the subset this service returns (empty = all)


class GetModelInfoQuery(Query[ModelInfo]):
    pass


@query_handler(GetModelInfoQuery)
class GetModelInfoHandler(IQueryHandler[GetModelInfoQuery, ModelInfo]):
    def __init__(self, settings: DetectionSettings, detectors: DetectorRegistry) -> None:
        self._settings = settings
        self._detectors = detectors

    async def execute(self, query: GetModelInfoQuery) -> ModelInfo:
        s = self._settings
        detector = self._detectors.get()
        return ModelInfo(
            name=detector.name,
            task=detector.task,
            device=detector.device,
            image_size=s.image_size,
            confidence_threshold=s.confidence_threshold,
            iou_threshold=s.iou_threshold,
            classes=detector.names,
            returned_classes=s.allowed_classes,
        )
