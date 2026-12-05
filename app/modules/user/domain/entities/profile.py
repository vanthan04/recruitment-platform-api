from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.enums.gender import Gender


@dataclass(kw_only=True)
class Profile(BaseEntity):
    full_name: str
    user_id: str
    birth_date: datetime | None = None
    gender: Gender | None = None
    phone_number: str | None = None
    avatar_url: str | None = None
    headline: str | None = None
    summary: str | None = None
