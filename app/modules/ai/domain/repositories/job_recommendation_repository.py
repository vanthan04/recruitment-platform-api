"""Reads behind job recommendations: what the candidate knows (from their
analyzed CVs) and which jobs they could still apply to."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

RECOMMENDATION_CANDIDATE_POOL = 300
"""How many of the newest open jobs are scored per request. Matching happens in
memory (see ``rank_jobs_by_skill_match``), so this bounds the work; on a larger
catalogue the very oldest open jobs are simply not considered."""


@dataclass(frozen=True)
class CandidateSkillProfile:
    has_analyzed_cv: bool
    """Whether at least one of the candidate's published CVs finished AI analysis."""
    skills: list[str]
    """Union of those CVs' skills — normalized (trimmed, lowercased), de-duplicated."""


@dataclass(frozen=True)
class RecommendedJobCompany:
    id: str
    name: str
    logo_url: str | None


@dataclass(frozen=True, kw_only=True)
class RecommendableJobRecord:
    id: str
    title: str
    location: str
    employment_type: str
    work_mode: str
    level: str | None
    salary_min: int | None
    salary_max: int | None
    currency: str
    expires_at: datetime | None
    created_at: datetime
    company: RecommendedJobCompany
    skill_names: list[str]
    """The job's required skills, as the skill catalogue names them ("NestJS")."""


class IJobRecommendationRepository(ABC):
    @abstractmethod
    async def find_candidate_skill_profile(self, user_id: str) -> CandidateSkillProfile: ...

    @abstractmethod
    async def find_open_jobs_not_applied_by(
        self, user_id: str, limit: int
    ) -> list[RecommendableJobRecord]:
        """Open, unexpired, not deleted jobs listing at least one skill that this
        candidate never applied to (withdrawn included — one application per job,
        ever), newest first."""

    @abstractmethod
    async def find_skill_display_names(self, normalized_skills: list[str]) -> dict[str, str]:
        """The catalogue's spelling ("MySQL") of the given normalized skills, keyed
        by the normalized form. Skills the catalogue does not know are absent."""
