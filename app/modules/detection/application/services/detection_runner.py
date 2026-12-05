"""Inference + sampling, independent of the web framework and of OpenCV."""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.modules.detection.application.ports.detector_port import IDetector, Image
from app.modules.detection.application.ports.media_decoder_port import IVideoSource
from app.modules.detection.domain.entities.detection import (
    ImageDetectionResult,
    VideoDetectionResult,
    VideoFrameDetections,
)
from app.modules.detection.domain.exceptions.detection_exceptions import (
    InvalidMediaException,
    MediaTooLargeException,
)
from app.modules.detection.domain.services.detection_normalizer import normalize_detections


@dataclass
class DetectionContext:
    detector: IDetector
    allowed_classes: list[str]
    min_confidence: float


def detect_image(ctx: DetectionContext, image: Image) -> ImageDetectionResult:
    height, width = image.shape[:2]
    started = time.perf_counter()
    raw = ctx.detector.detect(image)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return ImageDetectionResult(
        image_width=width,
        image_height=height,
        detections=normalize_detections(
            raw, ctx.detector.names, width, height, ctx.allowed_classes, ctx.min_confidence
        ),
        inference_ms=round(elapsed_ms, 2),
    )


def detect_video(
    ctx: DetectionContext,
    source: IVideoSource,
    sample_interval_ms: int,
    max_sampled_frames: int,
    max_dimension: int,
) -> VideoDetectionResult:
    """Offline experiments: run detection on one frame every ``sample_interval_ms``."""
    fps, width, height = source.fps, source.width, source.height
    if fps <= 0 or width <= 0 or height <= 0:
        raise InvalidMediaException("INVALID_VIDEO", "The video has no readable frames")
    if width > max_dimension or height > max_dimension:
        raise MediaTooLargeException(
            "VIDEO_TOO_LARGE", f"Video is {width}x{height}; maximum side is {max_dimension}px"
        )

    frames: list[VideoFrameDetections] = []
    total_ms = 0.0
    next_sample_ms = 0.0
    index = 0
    truncated = False
    while True:
        ok, frame = source.read()
        if not ok:
            break
        timestamp_ms = index * 1000.0 / fps
        if timestamp_ms + 1e-6 >= next_sample_ms:
            if len(frames) >= max_sampled_frames:
                truncated = True
                break
            result = detect_image(ctx, frame)
            total_ms += result.inference_ms
            frames.append(
                VideoFrameDetections(
                    frame_index=index,
                    timestamp_ms=round(timestamp_ms),
                    detections=result.detections,
                )
            )
            next_sample_ms += sample_interval_ms
        index += 1

    if not frames:
        raise InvalidMediaException("INVALID_VIDEO", "The video has no readable frames")
    decoded = max(index, source.frame_count)
    return VideoDetectionResult(
        video_width=width,
        video_height=height,
        fps=round(fps, 3),
        duration_ms=round(decoded * 1000.0 / fps),
        sample_interval_ms=sample_interval_ms,
        sampled_frames=len(frames),
        truncated=truncated,
        frames=frames,
        inference_ms_total=round(total_ms, 2),
    )
