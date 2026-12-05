"""Response contract. JSON is camelCase, the same as the API / frontend side."""

from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.detection.application.queries.get_model_info_query import ModelInfo
from app.modules.detection.domain.entities.detection import (
    ImageDetectionResult,
    VideoDetectionResult,
)

T = TypeVar("T")


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class BoundingBoxDto(CamelModel):
    x: int
    y: int
    width: int
    height: int


class DetectionDto(CamelModel):
    class_id: int
    class_name: str
    confidence: float
    bounding_box: BoundingBoxDto


class ImageDetectionDto(CamelModel):
    image_width: int
    image_height: int
    detections: list[DetectionDto]
    inference_ms: float

    @classmethod
    def from_domain(cls, result: ImageDetectionResult) -> ImageDetectionDto:
        return cls.model_validate(result)


class VideoFrameDetectionsDto(CamelModel):
    frame_index: int
    timestamp_ms: int
    detections: list[DetectionDto]


class VideoDetectionDto(CamelModel):
    video_width: int
    video_height: int
    fps: float
    duration_ms: int
    sample_interval_ms: int
    sampled_frames: int
    truncated: bool
    frames: list[VideoFrameDetectionsDto]
    inference_ms_total: float

    @classmethod
    def from_domain(cls, result: VideoDetectionResult) -> VideoDetectionDto:
        return cls.model_validate(result)


class ModelInfoDto(CamelModel):
    name: str
    task: str
    device: str
    image_size: int
    confidence_threshold: float
    iou_threshold: float
    classes: dict[int, str]
    returned_classes: list[str]

    @classmethod
    def from_domain(cls, info: ModelInfo) -> ModelInfoDto:
        return cls.model_validate(info)


class HealthDto(CamelModel):
    status: Literal["ok", "unavailable"]
    model_loaded: bool


class Envelope(CamelModel, Generic[T]):
    success: Literal[True] = True
    data: T
