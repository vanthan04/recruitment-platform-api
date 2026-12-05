from __future__ import annotations

import math

from app.modules.detection.domain.entities.detection import BoundingBox, Detection, RawDetection


def normalize_detections(
    raw: list[RawDetection],
    names: dict[int, str],
    image_width: int,
    image_height: int,
    allowed_classes: list[str],
    min_confidence: float,
) -> list[Detection]:
    """Model output -> contract: clamp to the image, top-left + size in whole
    pixels, drop empty boxes / unwanted classes / low confidence, most confident first."""
    allowed = set(allowed_classes)
    out: list[Detection] = []
    for d in raw:
        name = names.get(d.class_id)
        if name is None or (allowed and name not in allowed):
            continue
        if not math.isfinite(d.confidence) or d.confidence < min_confidence:
            continue
        x1 = min(max(round(d.x1), 0), image_width)
        y1 = min(max(round(d.y1), 0), image_height)
        x2 = min(max(round(d.x2), 0), image_width)
        y2 = min(max(round(d.y2), 0), image_height)
        if x2 <= x1 or y2 <= y1:
            continue
        out.append(
            Detection(
                class_id=d.class_id,
                class_name=name,
                confidence=round(d.confidence, 4),
                bounding_box=BoundingBox(x=x1, y=y1, width=x2 - x1, height=y2 - y1),
            )
        )
    out.sort(key=lambda det: det.confidence, reverse=True)
    return out
