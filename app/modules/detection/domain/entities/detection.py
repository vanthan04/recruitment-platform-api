"""Detection results. Bounding boxes are integer **pixel** coordinates in the
**original** image: ``x``/``y`` is the top-left corner, ``width``/``height``
extend right/down, always clamped inside the image."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RawDetection:
    """A model output in original-image pixels, corners form: (x1, y1) top-left,
    (x2, y2) bottom-right."""

    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float
    class_id: int


@dataclass(frozen=True)
class BoundingBox:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    bounding_box: BoundingBox


@dataclass(frozen=True)
class ImageDetectionResult:
    image_width: int
    image_height: int
    detections: list[Detection]
    inference_ms: float


@dataclass(frozen=True)
class VideoFrameDetections:
    frame_index: int
    timestamp_ms: int
    detections: list[Detection]


@dataclass(frozen=True)
class VideoDetectionResult:
    video_width: int
    video_height: int
    fps: float
    duration_ms: int
    sample_interval_ms: int
    sampled_frames: int
    # True when the video had more sample points than the configured cap.
    truncated: bool
    frames: list[VideoFrameDetections] = field(default_factory=list)
    inference_ms_total: float = 0.0
