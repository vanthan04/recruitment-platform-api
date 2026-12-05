from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.modules.ai.domain.entities.cv_analysis import CvAnalysis


@dataclass(frozen=True)
class CvFileInfo:
    cv_id: str
    user_id: str
    file_key: str
    mime_type: str
    file_type: str


@dataclass(frozen=True, kw_only=True)
class CandidateSearchFilters:
    skills: list[str]
    """Normalized (trimmed, lowercased) skill names — see ``normalize_skills``."""
    job_id: str
    """Restricts the pool to candidates who applied to this job: AI candidate
    discovery is the recruiter's own applicant pool per job, never a
    platform-wide résumé search. Required: every caller has an authorized job
    in scope."""
    limit: int
    """Deterministic pool size cap — see AI_MAX_CANDIDATES."""
    min_experience_years: float | None = None


@dataclass(frozen=True, kw_only=True)
class CandidateSearchResult:
    """One row of the candidate pool: a read model joining user -> profile ->
    cv -> analysis. Deliberately carries no PII the ranking step does not need
    (email, phone, birth date)."""

    candidate_id: str
    full_name: str
    headline: str | None
    cv_id: str
    skills: list[str]
    experience_years: float | None
    education: list[str]
    summary: str | None

    def to_json(self) -> dict[str, Any]:
        """What the AI tools return (camelCase, as the NestJS tools did)."""
        return {
            "candidateId": self.candidate_id,
            "fullName": self.full_name,
            "headline": self.headline,
            "cvId": self.cv_id,
            "skills": self.skills,
            "experienceYears": self.experience_years,
            "education": self.education,
            "summary": self.summary,
        }


class ICvAnalysisRepository(ABC):
    @abstractmethod
    async def find_by_cv_id(self, cv_id: str) -> CvAnalysis | None: ...

    @abstractmethod
    async def save(self, analysis: CvAnalysis) -> CvAnalysis:
        """Upsert by ``cv_id`` — one analysis row per CV."""

    @abstractmethod
    async def claim_pending_cv_ids(self, limit: int, stale_after_ms: float) -> list[str]:
        """Atomically claims up to ``limit`` CVs with no analysis yet, or left
        PENDING/FAILED by an earlier attempt (the safety-net cron).

        "Claims": before returning, each returned CV's analysis row is created or
        gets ``processing_started_at = now``, so the cron's next tick skips a CV
        still being analyzed unless that claim is older than ``stale_after_ms``
        (the process that claimed it most likely died before saving).
        """

    @abstractmethod
    async def search_candidate_pool(
        self, filters: CandidateSearchFilters
    ) -> list[CandidateSearchResult]:
        """The deterministic filtering step: only CVs whose analysis is COMPLETED."""

    @abstractmethod
    async def find_candidate_by_user_id(
        self, user_id: str, job_id: str
    ) -> CandidateSearchResult | None:
        """One candidate's analyzed profile for the get_candidate tool, scoped to
        ``job_id``'s applicant pool: ``None`` if they never applied to that job."""

    @abstractmethod
    async def find_by_cv_id_for_job(self, cv_id: str, job_id: str) -> CvAnalysis | None:
        """One CV's analysis for the get_cv_analysis tool, scoped to ``job_id``'s
        applicant pool the same way as ``find_candidate_by_user_id``. Separate from
        ``find_by_cv_id``, which the analysis service uses with no job in scope."""

    @abstractmethod
    async def find_cv_file_info(self, cv_id: str) -> CvFileInfo | None:
        """What it takes to download and extract a CV's text (not deleted CVs only)."""
