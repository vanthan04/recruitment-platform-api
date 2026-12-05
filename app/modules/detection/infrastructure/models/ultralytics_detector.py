"""YOLO via Ultralytics. ``ultralytics`` (and so torch) is imported lazily in
``load`` so the API, its validation and its tests run without the ML stack."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

import numpy as np

from app.modules.detection.detection_settings import DetectionSettings
from app.modules.detection.domain.entities.detection import RawDetection

logger = logging.getLogger(__name__)


def prepare_ultralytics() -> None:
    """Call before the first ``import ultralytics`` in the process.

    - Keeps Ultralytics' settings file inside the project (or the container)
      instead of the user's profile, so the change below is not machine-wide.
    - Turns off its anonymous usage analytics ("sync"): this service handles
      interview footage and makes no outbound calls besides fetching weights.
    - Stops it from pip-installing packages at runtime.
    """
    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path(".ultralytics").resolve()))
    os.environ.setdefault("YOLO_AUTOINSTALL", "false")
    from ultralytics import settings as yolo_settings

    if yolo_settings.get("sync", True):
        yolo_settings.update({"sync": False})


class UltralyticsDetector:
    """Loaded once at startup and reused for every request."""

    task = "detect"

    def __init__(self, settings: DetectionSettings) -> None:
        self._settings = settings
        self._model = None
        # Ultralytics models are not safe to call from several threads at once.
        self._lock = threading.Lock()
        self.name = Path(settings.model_path).stem
        self.device = settings.device
        self.names: dict[int, str] = {}
        self._class_ids: list[int] | None = None

    def load(self) -> None:
        prepare_ultralytics()
        from ultralytics import YOLO  # heavy import, deferred on purpose

        model = YOLO(self._settings.model_path)
        if getattr(model, "task", "detect") != "detect":
            raise RuntimeError(f"{self._settings.model_path} is not a detection model")
        self.names = {int(k): str(v) for k, v in model.names.items()}

        wanted = self._settings.allowed_classes
        if wanted:
            by_name = {v: k for k, v in self.names.items()}
            unknown = [c for c in wanted if c not in by_name]
            if unknown:
                # Validate the configured labels against the real model.
                raise RuntimeError(f"Model does not know these classes: {unknown}")
            self._class_ids = [by_name[c] for c in wanted]

        self._model = model
        # One warm-up pass so the first real request doesn't pay the setup cost.
        size = self._settings.image_size
        self.detect(np.zeros((size, size, 3), np.uint8))
        logger.info("Loaded %s on %s (%d classes)", self.name, self.device, len(self.names))

    def detect(self, image_bgr: np.ndarray) -> list[RawDetection]:
        if self._model is None:
            raise RuntimeError("Model is not loaded")
        s = self._settings
        with self._lock:
            results = self._model.predict(
                image_bgr,
                conf=s.confidence_threshold,
                iou=s.iou_threshold,
                imgsz=s.image_size,
                device=s.device,
                classes=self._class_ids,
                verbose=False,
            )
        boxes = results[0].boxes
        xyxy = boxes.xyxy.cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        cls = boxes.cls.cpu().numpy()
        return [
            RawDetection(float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(c), int(k))
            for b, c, k in zip(xyxy, conf, cls, strict=True)
        ]
