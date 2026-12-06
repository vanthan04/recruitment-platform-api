"""Port of skill-match.spec.ts, get-job-recommendations.query.spec.ts and
job-recommendation.infra-repository.spec.ts."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from app.common.dtos.api_response import to_jsonable
from app.modules.ai.application.queries.get_job_recommendations_query import (
    MAX_RECOMMENDATIONS,
    GetJobRecommendationsHandler,
    GetJobRecommendationsQuery,
)
from app.modules.ai.domain.repositories.job_recommendation_repository import (
    RECOMMENDATION_CANDIDATE_POOL,
    CandidateSkillProfile,
    IJobRecommendationRepository,
    RecommendableJobRecord,
    RecommendedJobCompany,
)
from app.modules.ai.domain.services.skill_match import (
    SkillMatch,
    match_job_skills,
    rank_jobs_by_skill_match,
    rank_value,
)
from app.modules.ai.infrastructure.persistence.sqlalchemy.job_recommendation_sqlalchemy_repository import (  # noqa: E501
    JobRecommendationSqlAlchemyRepository,
)

# ─── skill_match ─────────────────────────────────────────────


@dataclass(frozen=True)
class _Job:
    id: str
    skill_names: list[str]
    created_at: datetime


def job(job_id: str, skill_names: list[str], created_at: str = "2026-06-01T00:00:00+00:00") -> _Job:
    return _Job(job_id, skill_names, datetime.fromisoformat(created_at))


class TestMatchJobSkills:
    candidate = {"nestjs", "postgresql", "docker"}

    def test_splits_into_matched_and_missing_in_the_jobs_spelling(self) -> None:
        assert match_job_skills(["NestJS", "Kubernetes", "PostgreSQL"], self.candidate) == (
            SkillMatch(["NestJS", "PostgreSQL"], ["Kubernetes"], 2 / 3)
        )

    def test_compares_case_and_whitespace_insensitively(self) -> None:
        assert match_job_skills(["  Docker ", "NESTJS"], self.candidate).matched_skills == [
            "Docker",
            "NESTJS",
        ]

    def test_counts_a_skill_listed_twice_only_once(self) -> None:
        assert match_job_skills(["NestJS", "nestjs", "Go"], self.candidate) == SkillMatch(
            ["NestJS"], ["Go"], 0.5
        )

    def test_scores_zero_for_a_job_with_no_skills(self) -> None:
        assert match_job_skills([], self.candidate) == SkillMatch([], [], 0)
        assert match_job_skills(["  "], self.candidate).score == 0


def _m(matched: int, total: int) -> float:
    return rank_value(SkillMatch(["x"] * matched, ["y"] * (total - matched), matched / total))


class TestRankValue:
    def test_a_one_skill_job_does_not_beat_a_well_covered_bigger_one(self) -> None:
        assert _m(1, 1) < _m(3, 4)
        assert _m(1, 1) == pytest.approx(0.5)
        assert _m(3, 4) == pytest.approx(0.6)

    def test_still_prefers_full_coverage_of_a_real_requirement_set(self) -> None:
        assert _m(4, 4) > _m(3, 4)
        assert _m(2, 2) > _m(1, 1)

    def test_keeps_a_broad_posting_with_few_matches_low(self) -> None:
        assert _m(3, 10) < _m(2, 2)


class TestRankJobsBySkillMatch:
    skills = ["NestJS", "PostgreSQL", "Docker", "TypeScript"]

    def test_returns_nothing_when_the_candidate_has_no_skills(self) -> None:
        assert rank_jobs_by_skill_match([job("a", ["NestJS"])], [], 10) == []

    def test_drops_jobs_matching_no_skill(self) -> None:
        result = rank_jobs_by_skill_match(
            [job("a", ["Rust", "Go"]), job("b", ["NestJS"])], self.skills, 10
        )
        assert [r.job.id for r in result] == ["b"]

    def test_orders_by_smoothed_coverage(self) -> None:
        result = rank_jobs_by_skill_match(
            [
                job("one-of-one", ["TypeScript"]),
                job("two-of-six", ["NestJS", "Docker", "Go", "Rust", "Kafka", "Scala"]),
                job("three-of-four", ["NestJS", "PostgreSQL", "Docker", "Kubernetes"]),
                job("four-of-four", ["NestJS", "PostgreSQL", "Docker", "TypeScript"]),
            ],
            self.skills,
            10,
        )
        assert [r.job.id for r in result] == [
            "four-of-four",
            "three-of-four",
            "one-of-one",
            "two-of-six",
        ]

    def test_breaks_ties_by_skills_matched_then_newest(self) -> None:
        result = rank_jobs_by_skill_match(
            [
                job("older-1-of-2", ["NestJS", "Go"], "2026-01-01T00:00:00+00:00"),
                job(
                    "2-of-5",
                    ["NestJS", "Docker", "Go", "Rust", "Kafka"],
                    "2026-01-01T00:00:00+00:00",
                ),
                job("newer-1-of-2", ["Docker", "Rust"], "2026-06-01T00:00:00+00:00"),
            ],
            self.skills,
            10,
        )
        assert [r.job.id for r in result] == ["2-of-5", "newer-1-of-2", "older-1-of-2"]

    def test_full_ties_keep_the_input_order(self) -> None:
        jobs = [job(f"j{i}", ["NestJS"]) for i in range(4)]
        assert [r.job.id for r in rank_jobs_by_skill_match(jobs, self.skills, 10)] == [
            "j0",
            "j1",
            "j2",
            "j3",
        ]

    def test_returns_at_most_limit_jobs(self) -> None:
        jobs = [job(f"j{i}", ["NestJS"]) for i in range(5)]
        assert len(rank_jobs_by_skill_match(jobs, self.skills, 3)) == 3
        assert rank_jobs_by_skill_match(jobs, self.skills, 0) == []

    def test_reports_the_plain_score_with_matched_and_missing(self) -> None:
        [top] = rank_jobs_by_skill_match([job("a", ["NestJS", "Kubernetes"])], self.skills, 10)
        assert (top.matched_skills, top.missing_skills, top.score) == (
            ["NestJS"],
            ["Kubernetes"],
            0.5,
        )

    def test_normalizes_the_candidates_skills_too(self) -> None:
        [top] = rank_jobs_by_skill_match([job("a", ["NestJS"])], ["  NESTJS  "], 10)
        assert top.matched_skills == ["NestJS"]


# ─── GetJobRecommendationsHandler ────────────────────────────

CREATED = datetime(2026, 6, 1, tzinfo=UTC)


def record(job_id: str, skill_names: list[str], **overrides: Any) -> RecommendableJobRecord:
    fields: dict[str, Any] = {
        "id": job_id,
        "title": f"Job {job_id}",
        "location": "Hà Nội",
        "employment_type": "FULL_TIME",
        "work_mode": "HYBRID",
        "level": "MIDDLE",
        "salary_min": 20000000,
        "salary_max": 35000000,
        "currency": "VND",
        "expires_at": None,
        "created_at": CREATED,
        "company": RecommendedJobCompany(id="c1", name="Acme", logo_url=None),
        "skill_names": skill_names,
    }
    fields.update(overrides)
    return RecommendableJobRecord(**fields)


class TestGetJobRecommendationsHandler:
    def setup_method(self) -> None:
        self.repo = create_autospec(IJobRecommendationRepository, instance=True)
        self.repo.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=True, skills=["nestjs", "postgresql", "docker"]
        )
        self.repo.find_open_jobs_not_applied_by.return_value = []
        self.repo.find_skill_display_names.return_value = {}
        self.handler = GetJobRecommendationsHandler(self.repo)

    async def test_no_analyzed_cv_loads_no_jobs_and_says_so(self) -> None:
        self.repo.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=False, skills=[]
        )
        result = await self.handler.execute(GetJobRecommendationsQuery("u1"))
        assert to_jsonable(result) == {"hasAnalyzedCv": False, "candidateSkills": [], "items": []}
        self.repo.find_open_jobs_not_applied_by.assert_not_called()
        self.repo.find_skill_display_names.assert_not_called()

    async def test_analyzed_cv_without_skills_returns_nothing_but_reports_it(self) -> None:
        self.repo.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=True, skills=[]
        )
        result = await self.handler.execute(GetJobRecommendationsQuery("u1"))
        assert to_jsonable(result) == {"hasAnalyzedCv": True, "candidateSkills": [], "items": []}
        self.repo.find_open_jobs_not_applied_by.assert_not_called()

    async def test_scores_the_open_not_applied_jobs_of_the_candidate_pool(self) -> None:
        await self.handler.execute(GetJobRecommendationsQuery("u1"))
        self.repo.find_open_jobs_not_applied_by.assert_awaited_once_with(
            "u1", RECOMMENDATION_CANDIDATE_POOL
        )

    async def test_returns_ranked_jobs_with_matched_missing_and_a_rounded_score(self) -> None:
        self.repo.find_open_jobs_not_applied_by.return_value = [
            record("partial", ["NestJS", "Kubernetes", "Go"]),
            record("full", ["NestJS", "PostgreSQL", "Docker"]),
            record("none", ["Rust"]),
        ]
        result = await self.handler.execute(GetJobRecommendationsQuery("u1"))
        assert result.has_analyzed_cv is True
        assert result.candidate_skills == ["nestjs", "postgresql", "docker"]
        assert [i.job.id for i in result.items] == ["full", "partial"]
        assert result.items[1].matched_skills == ["NestJS"]
        assert result.items[1].missing_skills == ["Kubernetes", "Go"]
        assert result.items[1].match_score == 0.33
        assert result.items[0].match_score == 1

    async def test_shows_skills_in_the_catalogue_spelling_keeping_unknown_ones(self) -> None:
        self.repo.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=True, skills=["mysql", ".net / c#", "automation testing"]
        )
        self.repo.find_skill_display_names.return_value = {
            "mysql": "MySQL",
            ".net / c#": ".NET / C#",
        }
        self.repo.find_open_jobs_not_applied_by.return_value = [record("a", ["MySQL", "Go"])]
        result = await self.handler.execute(GetJobRecommendationsQuery("u1"))
        self.repo.find_skill_display_names.assert_awaited_once_with(
            ["mysql", ".net / c#", "automation testing"]
        )
        assert result.candidate_skills == ["MySQL", ".NET / C#", "automation testing"]
        # Matching still runs on the normalized skills.
        assert result.items[0].matched_skills == ["MySQL"]

    async def test_sends_only_the_cards_fields_of_a_job(self) -> None:
        self.repo.find_open_jobs_not_applied_by.return_value = [record("a", ["NestJS"])]
        [item] = (await self.handler.execute(GetJobRecommendationsQuery("u1"))).items
        assert to_jsonable(item.job) == {
            "id": "a",
            "title": "Job a",
            "location": "Hà Nội",
            "employmentType": "FULL_TIME",
            "workMode": "HYBRID",
            "level": "MIDDLE",
            "salaryMin": 20000000,
            "salaryMax": 35000000,
            "currency": "VND",
            "expiresAt": None,
            "createdAt": to_jsonable(CREATED),
            "company": {"id": "c1", "name": "Acme", "logoUrl": None},
        }

    async def test_caps_results_and_returns_at_least_one_when_asked_for_zero(self) -> None:
        self.repo.find_open_jobs_not_applied_by.return_value = [
            record(f"j{i}", ["NestJS"]) for i in range(30)
        ]
        for limit, expected in ((100, MAX_RECOMMENDATIONS), (3, 3), (0, 1)):
            result = await self.handler.execute(GetJobRecommendationsQuery("u1", limit))
            assert len(result.items) == expected

    async def test_rounds_half_up_like_math_round(self) -> None:
        self.repo.find_candidate_skill_profile.return_value = CandidateSkillProfile(
            has_analyzed_cv=True, skills=["a"]
        )
        # 1 of 8 = 0.125 -> 0.13 (round-half-even would give 0.12).
        self.repo.find_open_jobs_not_applied_by.return_value = [
            record("j", ["a", "b", "c", "d", "e", "f", "g", "h"])
        ]
        [item] = (await self.handler.execute(GetJobRecommendationsQuery("u1"))).items
        assert item.match_score == 0.13


# ─── JobRecommendationSqlAlchemyRepository ───────────────────


def fake_db(session: MagicMock) -> MagicMock:
    @asynccontextmanager
    async def _session() -> Any:
        yield session

    db = MagicMock()
    db.session = _session
    return db


def _scalars(values: list[Any]) -> MagicMock:
    result = MagicMock()
    result.all.return_value = values
    return result


class TestJobRecommendationSqlAlchemyRepository:
    async def test_merges_the_skills_of_all_analyzed_cvs_normalized_and_deduplicated(
        self,
    ) -> None:
        session = MagicMock()
        session.scalars = AsyncMock(
            return_value=_scalars([["nestjs", "docker"], ["Docker", " PostgreSQL "]])
        )
        profile = await JobRecommendationSqlAlchemyRepository(
            fake_db(session)
        ).find_candidate_skill_profile("u1")
        assert profile == CandidateSkillProfile(
            has_analyzed_cv=True, skills=["nestjs", "docker", "postgresql"]
        )

    async def test_reports_no_analyzed_cv_when_there_is_none(self) -> None:
        session = MagicMock()
        session.scalars = AsyncMock(return_value=_scalars([]))
        profile = await JobRecommendationSqlAlchemyRepository(
            fake_db(session)
        ).find_candidate_skill_profile("u1")
        assert profile == CandidateSkillProfile(has_analyzed_cv=False, skills=[])

    async def test_distinguishes_analyzed_without_skills_from_not_analyzed(self) -> None:
        session = MagicMock()
        session.scalars = AsyncMock(return_value=_scalars([[]]))
        profile = await JobRecommendationSqlAlchemyRepository(
            fake_db(session)
        ).find_candidate_skill_profile("u1")
        assert profile == CandidateSkillProfile(has_analyzed_cv=True, skills=[])

    async def test_flattens_the_skill_relation_into_plain_skill_names(self) -> None:
        job_row = MagicMock(
            id="j1",
            title="Backend",
            location="HCMC",
            employment_type="FULL_TIME",
            work_mode="REMOTE",
            level=None,
            salary_min=None,
            salary_max=None,
            currency="VND",
            expires_at=None,
            created_at=CREATED,
        )
        company_row = MagicMock(id="c1", logo_url=None)
        company_row.name = "Acme"
        jobs_result = MagicMock()
        jobs_result.all.return_value = [(job_row, company_row)]
        skills_result = MagicMock()
        skills_result.all.return_value = [("j1", "NestJS"), ("j1", "Docker")]
        session = MagicMock()
        session.execute = AsyncMock(side_effect=[jobs_result, skills_result])

        [found] = await JobRecommendationSqlAlchemyRepository(
            fake_db(session)
        ).find_open_jobs_not_applied_by("u1", 300)

        assert found == record(
            "j1",
            ["NestJS", "Docker"],
            title="Backend",
            location="HCMC",
            work_mode="REMOTE",
            level=None,
            salary_min=None,
            salary_max=None,
        )
        assert session.execute.await_count == 2

    async def test_loads_no_skills_when_there_are_no_jobs(self) -> None:
        jobs_result = MagicMock()
        jobs_result.all.return_value = []
        session = MagicMock()
        session.execute = AsyncMock(return_value=jobs_result)
        assert (
            await JobRecommendationSqlAlchemyRepository(
                fake_db(session)
            ).find_open_jobs_not_applied_by("u1", 300)
            == []
        )
        assert session.execute.await_count == 1

    async def test_maps_to_the_catalogue_spelling_first_entry_winning(self) -> None:
        session = MagicMock()
        session.scalars = AsyncMock(return_value=_scalars(["MySQL", " .NET / C# ", "mysql"]))
        names = await JobRecommendationSqlAlchemyRepository(
            fake_db(session)
        ).find_skill_display_names(["mysql", ".net / c#", "automation testing"])
        assert names == {"mysql": "MySQL", ".net / c#": ".NET / C#"}

    async def test_queries_nothing_for_no_skills(self) -> None:
        session = MagicMock()
        session.scalars = AsyncMock()
        assert (
            await JobRecommendationSqlAlchemyRepository(fake_db(session)).find_skill_display_names(
                []
            )
            == {}
        )
        session.scalars.assert_not_called()
