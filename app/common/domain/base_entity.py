from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow


@dataclass(kw_only=True)
class BaseEntity:
    """Port of common/domain/base.entity.ts — id + timestamps for every entity."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=utcnow)
    updated_at: datetime = field(default_factory=utcnow)
