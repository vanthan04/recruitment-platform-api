from __future__ import annotations

from typing import Any, Protocol

from app.modules.detection.domain.entities.detection import RawDetection

Image = Any
"""A decoded BGR image (``numpy.ndarray`` of shape (height, width, 3))."""


class IDetector(Protocol):
    """The object-detection model. Implemented by UltralyticsDetector; tests use a fake."""

    name: str
    task: str
    device: str
    names: dict[int, str]

    def detect(self, image_bgr: Image) -> list[RawDetection]: ...
