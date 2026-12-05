from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity


@dataclass(kw_only=True)
class Bookmark(BaseEntity):
    """A candidate's saved job. The table has no updatedAt; the inherited field is unused."""

    user_id: str
    job_id: str
