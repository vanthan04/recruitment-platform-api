from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import cv2
import numpy as np

from app.modules.detection.application.ports.media_decoder_port import (
    IMediaDecoderPort,
    IVideoSource,
)
from app.modules.detection.domain.exceptions.detection_exceptions import (
    InvalidMediaException,
    MediaTooLargeException,
)


class _OpenCvVideoSource:
    def __init__(self, capture: cv2.VideoCapture) -> None:
        self._capture = capture
        self.fps = capture.get(cv2.CAP_PROP_FPS) or 0.0
        self.frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    def read(self) -> tuple[bool, np.ndarray | None]:
        return self._capture.read()


class OpenCvMediaDecoder(IMediaDecoderPort):
    def decode_image(self, data: bytes, max_bytes: int, max_dimension: int) -> np.ndarray:
        if not data:
            raise InvalidMediaException("EMPTY_FILE", "The uploaded file is empty")
        if len(data) > max_bytes:
            raise MediaTooLargeException("FILE_TOO_LARGE", f"File exceeds {max_bytes} bytes")
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        # The declared content type is only a hint: this is the real check.
        if image is None:
            raise InvalidMediaException("INVALID_IMAGE", "The file is not a decodable image")
        height, width = image.shape[:2]
        if width > max_dimension or height > max_dimension:
            raise MediaTooLargeException(
                "IMAGE_TOO_LARGE",
                f"Image is {width}x{height}; maximum side is {max_dimension}px",
            )
        return image

    @contextmanager
    def open_video(self, data: bytes, suffix: str) -> Iterator[IVideoSource]:
        # OpenCV reads videos from a path, so the upload goes to a temp file
        # that is always removed afterwards: uploaded media is never kept.
        fd, tmp_name = tempfile.mkstemp(suffix=suffix)
        capture: cv2.VideoCapture | None = None
        try:
            with os.fdopen(fd, "wb") as tmp:
                tmp.write(data)
            capture = cv2.VideoCapture(tmp_name)
            if not capture.isOpened():
                raise InvalidMediaException("INVALID_VIDEO", "The file is not a readable video")
            yield _OpenCvVideoSource(capture)
        finally:
            if capture is not None:
                capture.release()
            Path(tmp_name).unlink(missing_ok=True)
