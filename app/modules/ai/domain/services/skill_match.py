"""Deterministic skill matching between a job and a candidate — the basis of
job recommendations. No model call: the candidate's skills were already
extracted by the AI CV analysis (``CvAnalysis.skills``, normalized), so ranking
is a plain set comparison: fast, free and reproducible."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.ai.domain.entities.cv_analysis import normalize_skills


@dataclass(frozen=True)
class SkillMatch:
    matched_skills: list[str]
    """The job's skills the candidate has, in the job's own spelling."""
    missing_skills: list[str]
    """The job's skills the candidate does not have (yet), in the job's spelling."""
    score: float
    """Share of the job's skills the candidate covers, 0..1."""


def match_job_skills(job_skill_names: Iterable[str], candidate_skills: set[str]) -> SkillMatch:
    """Compares a job's required skills (display names, "NestJS") with the
    candidate's normalized skills ("nestjs"). Duplicate job skills differing
    only in case/whitespace count once."""
    seen: set[str] = set()
    matched: list[str] = []
    missing: list[str] = []
    for name in job_skill_names:
        key = name.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        (matched if key in candidate_skills else missing).append(name.strip())
    total = len(matched) + len(missing)
    return SkillMatch(matched, missing, 0 if total == 0 else len(matched) / total)


class RankableJob(Protocol):
    @property
    def skill_names(self) -> list[str]: ...

    @property
    def created_at(self) -> datetime: ...


@dataclass(frozen=True)
class RankedJob[J: RankableJob]:
    job: J
    matched_skills: list[str]
    missing_skills: list[str]
    score: float


def rank_value(match: SkillMatch | RankedJob[RankableJob]) -> float:
    """What jobs are ordered by: coverage, smoothed so that a job listing very few
    skills cannot win on a technicality. Plain coverage puts "1 of 1" (100%)
    above "3 of 4" (75%); matched / (total + 1) keeps coverage's meaning but
    needs evidence: 1/1 -> 0.5, 2/2 -> 0.67, 3/4 -> 0.6, 4/4 -> 0.8,
    3/10 -> 0.27. Ordering only — users see the plain score."""
    total = len(match.matched_skills) + len(match.missing_skills)
    return len(match.matched_skills) / (total + 1)


def rank_jobs_by_skill_match[J: RankableJob](
    jobs: Iterable[J], candidate_skills: list[str], limit: int
) -> list[RankedJob[J]]:
    """Keeps the jobs the candidate matches at least one skill of, best first by
    ``rank_value``, then by most skills matched, then newest."""
    skill_set = set(normalize_skills(candidate_skills))
    if not skill_set or limit <= 0:
        return []

    ranked: list[RankedJob[J]] = []
    for job in jobs:
        match = match_job_skills(job.skill_names, skill_set)
        if match.matched_skills:
            ranked.append(RankedJob(job, match.matched_skills, match.missing_skills, match.score))
    # Stable, like Array.prototype.sort: full ties keep the repository's order.
    ranked.sort(
        key=lambda entry: (
            -rank_value(entry),
            -len(entry.matched_skills),
            -entry.job.created_at.timestamp(),
        )
    )
    return ranked[:limit]
