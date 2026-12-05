from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from typing import Protocol

from app.modules.detection.application.ports.detector_port import Image


class IVideoSource(Protocol):
    fps: float
    frame_count: int
    width: int
    height: int

    def read(self) -> tuple[bool, Image | None]: ...


class IMediaDecoderPort(ABC):
    @abstractmethod
    def decode_image(self, data: bytes, max_bytes: int, max_dimension: int) -> Image:
        """Raises InvalidMediaException / MediaTooLargeException."""

    @abstractmethod
    def open_video(self, data: bytes, suffix: str) -> AbstractContextManager[IVideoSource]:
        """A readable video over ``data``; nothing of it is kept once the context exits."""
