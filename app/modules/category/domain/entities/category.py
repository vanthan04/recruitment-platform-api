from __future__ import annotations

from dataclasses import dataclass

from app.common.domain.base_entity import BaseEntity


@dataclass(kw_only=True)
class Category(BaseEntity):
    """Category aggregate root: a shared, admin-managed name + slug taxonomy."""

    name: str
    slug: str

    def update_name(self, name: str) -> None:
        self.name = name
