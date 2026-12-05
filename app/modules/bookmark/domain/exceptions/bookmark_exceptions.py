from __future__ import annotations

from app.common.exceptions.domain_exception import EntityNotFoundException


class BookmarkedJobNotFoundException(EntityNotFoundException):
    def __init__(self, job_id: str | None = None) -> None:
        super().__init__("Job", job_id, "BOOKMARK_JOB_NOT_FOUND")
