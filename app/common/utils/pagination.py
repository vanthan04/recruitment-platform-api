from __future__ import annotations

from dataclasses import dataclass

DEFAULT_PAGE = 1
DEFAULT_LIMIT = 10


@dataclass(frozen=True)
class Pagination:
    page: int
    limit: int
    skip: int


def normalize_pagination(page: int | None, limit: int | None) -> Pagination:
    if page is None or page < 1:
        page = DEFAULT_PAGE
    if limit is None or limit < 1:
        limit = DEFAULT_LIMIT
    return Pagination(page=page, limit=limit, skip=(page - 1) * limit)
