from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity


@dataclass(kw_only=True)
class Category(BaseEntity):
    name: str
    slug: str

    def update_name(self, name: str) -> None:
        self.name = name
