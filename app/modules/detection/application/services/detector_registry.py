from __future__ import annotations

from app.modules.detection.application.ports.detector_port import IDetector
from app.modules.detection.domain.exceptions.detection_exceptions import (
    ModelUnavailableException,
)


class DetectorRegistry:
    """Holds the loaded model. Empty when loading failed: the service stays up,
    reporting ``unavailable`` (health 503, detection 503) instead of crashing."""

    def __init__(self) -> None:
        self._detector: IDetector | None = None

    def set(self, detector: IDetector | None) -> None:
        self._detector = detector

    @property
    def is_loaded(self) -> bool:
        return self._detector is not None

    def get(self) -> IDetector:
        if self._detector is None:
            raise ModelUnavailableException()
        return self._detector
