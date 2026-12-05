from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.common.domain.base_entity import BaseEntity
from app.common.utils.time import utcnow
from app.modules.ai.domain.value_objects.cv_analysis_status import CvAnalysisStatus


@dataclass(kw_only=True)
class CvAnalysis(BaseEntity):
    """Structured, AI-extracted facts about one CV's content, produced once and
    reused by every later candidate search/match.

    Owned by the ``ai`` module rather than ``cv``: ``ai`` already reads ``cv``
    one way, so ``cv`` persisting analyses would make the dependency circular.
    ``cv_id`` is an opaque cross-aggregate key, like ``JobApplication.cv_id``.
    """

    cv_id: str
    status: CvAnalysisStatus = CvAnalysisStatus.PENDING
    summary: str | None = None
    skills: list[str] = field(default_factory=list)
    """Normalized (trimmed, lowercased) for the array-overlap search filter."""
    experience_years: float | None = None
    education: list[str] = field(default_factory=list)
    extracted_text: str | None = None
    """Never logged or returned through any API — kept only to re-run analysis."""
    model: str | None = None
    analyzed_at: datetime | None = None
    failure_reason: str | None = None
    processing_started_at: datetime | None = None
    """Set only by ``claim_pending_cv_ids`` (see there); not a "last analyzed at"."""

    def mark_completed(
        self,
        *,
        summary: str,
        skills: list[str],
        experience_years: float | None,
        education: list[str],
        extracted_text: str,
        model: str,
    ) -> None:
        self.status = CvAnalysisStatus.COMPLETED
        self.summary = summary
        self.skills = normalize_skills(skills)
        self.experience_years = experience_years
        self.education = education
        self.extracted_text = extracted_text
        self.model = model
        self.analyzed_at = utcnow()
        self.failure_reason = None
        self.processing_started_at = None

    def mark_failed(self, reason: str) -> None:
        self.status = CvAnalysisStatus.FAILED
        self.failure_reason = reason
        self.analyzed_at = utcnow()
        self.processing_started_at = None

    @property
    def is_searchable(self) -> bool:
        return self.status == CvAnalysisStatus.COMPLETED


def normalize_skills(skills: list[str]) -> list[str]:
    """Trimmed + lowercased, de-duplicated (first occurrence wins) — shared by
    entity writes and search filters so both sides compare the same way."""
    seen: dict[str, None] = {}
    for skill in skills:
        key = skill.strip().lower()
        if key:
            seen.setdefault(key, None)
    return list(seen)
