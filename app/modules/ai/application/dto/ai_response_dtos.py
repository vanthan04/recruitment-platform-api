from __future__ import annotations

from datetime import datetime

from app.common.dtos.base_dto import ResponseModel


class RecommendedJobCompanyDto(ResponseModel):
    id: str
    name: str
    logo_url: str | None


class RecommendedJobSummaryDto(ResponseModel):
    """Exactly what a recommendation card needs — nothing else of the job."""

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
    company: RecommendedJobCompanyDto


class RecommendedJobDto(ResponseModel):
    job: RecommendedJobSummaryDto
    matched_skills: list[str]
    """The job's skills the candidate has, in the job's own spelling."""
    missing_skills: list[str]
    """The job's skills the candidate does not have, in the job's own spelling."""
    match_score: float
    """Share of the job's skills the candidate covers, 0..1 (two decimals)."""


class JobRecommendationsDto(ResponseModel):
    has_analyzed_cv: bool
    """False when none of the candidate's published CVs finished AI analysis —
    the client explains that recommendations need one instead of showing an
    empty list as "nothing matches"."""
    candidate_skills: list[str]
    """The skills recommendations were based on, in the catalogue's spelling
    ("MySQL"); a skill the catalogue does not know keeps its normalized form."""
    items: list[RecommendedJobDto]


class CandidateMatchResponseDto(ResponseModel):
    candidate_id: str
    score: int
    matched_skills: list[str]
    missing_skills: list[str]
    reason: str


class MatchingCandidatesResponseDto(ResponseModel):
    job_id: str
    matches: list[CandidateMatchResponseDto]


class ScreeningAnswerResponseDto(ResponseModel):
    job_id: str
    candidate_id: str
    answer: str


class JobDraftResponseDto(ResponseModel):
    title: str
    description: str
    requirements: list[str]
    benefits: list[str]
