"""ICvAnalysisRepository over SQLAlchemy, plus the candidate-search read model
(user -> profile -> cv -> analysis).

That join reads other modules' tables directly rather than through their
repositories — as the cv module reads job applications directly: a dedicated
cross-module port for one read-model query would add indirection without
avoiding any dependency cycle.
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import exists, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.sql.elements import ColumnElement

from app.common.database.database import Database
from app.common.database.models import (
    CvAnalysisModel,
    CvModel,
    JobApplicationModel,
    ProfileModel,
    RoleModel,
    UserModel,
)
from app.common.database.models.cv import CvAnalysisStatusColumn, CvStatusColumn
from app.common.enums.user_status import UserStatus
from app.common.utils.time import utcnow
from app.modules.ai.domain.entities.cv_analysis import CvAnalysis
from app.modules.ai.domain.repositories.cv_analysis_repository import (
    CandidateSearchFilters,
    CandidateSearchResult,
    CvFileInfo,
    ICvAnalysisRepository,
)
from app.modules.ai.domain.value_objects.cv_analysis_status import CvAnalysisStatus

_CANDIDATE_ROLE = "CANDIDATE"
_RECLAIMABLE = (CvAnalysisStatusColumn.PENDING, CvAnalysisStatusColumn.FAILED)


def _to_domain(raw: CvAnalysisModel) -> CvAnalysis:
    return CvAnalysis(
        id=raw.id,
        cv_id=raw.cv_id,
        status=CvAnalysisStatus(raw.status),
        summary=raw.summary,
        skills=list(raw.skills or []),
        experience_years=raw.experience_years,
        education=list(raw.education or []),
        extracted_text=raw.extracted_text,
        model=raw.model,
        analyzed_at=raw.analyzed_at,
        failure_reason=raw.failure_reason,
        processing_started_at=raw.processing_started_at,
        created_at=raw.created_at,
        updated_at=raw.updated_at,
    )


def _to_persistence(analysis: CvAnalysis) -> dict[str, Any]:
    return {
        "status": CvAnalysisStatusColumn(analysis.status),
        "summary": analysis.summary,
        "skills": analysis.skills,
        "experience_years": analysis.experience_years,
        "education": analysis.education,
        "extracted_text": analysis.extracted_text,
        "model": analysis.model,
        "analyzed_at": analysis.analyzed_at,
        "failure_reason": analysis.failure_reason,
        "processing_started_at": analysis.processing_started_at,
    }


def _applied_to(job_id: str, user_id_column: Any) -> ColumnElement[bool]:
    return exists().where(
        JobApplicationModel.user_id == user_id_column, JobApplicationModel.job_id == job_id
    )


def _analysis_matches(filters: CandidateSearchFilters | None) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [
        CvAnalysisModel.status == CvAnalysisStatusColumn.COMPLETED
    ]
    if filters is not None and filters.skills:
        # Prisma's `hasSome`: the arrays overlap (&&, backed by the GIN index).
        conditions.append(CvAnalysisModel.skills.overlap(filters.skills))
    if filters is not None and filters.min_experience_years is not None:
        conditions.append(CvAnalysisModel.experience_years >= filters.min_experience_years)
    return conditions


def _searchable_cv(filters: CandidateSearchFilters | None) -> list[ColumnElement[bool]]:
    return [
        CvModel.deleted_at.is_(None),
        CvModel.status == CvStatusColumn.PUBLISHED,
        *_analysis_matches(filters),
    ]


class CvAnalysisSqlAlchemyRepository(ICvAnalysisRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def find_by_cv_id(self, cv_id: str) -> CvAnalysis | None:
        async with self._db.session() as s:
            raw = await s.scalar(select(CvAnalysisModel).where(CvAnalysisModel.cv_id == cv_id))
            return _to_domain(raw) if raw else None

    async def find_by_cv_id_for_job(self, cv_id: str, job_id: str) -> CvAnalysis | None:
        stmt = (
            select(CvAnalysisModel)
            .join(CvModel, CvModel.id == CvAnalysisModel.cv_id)
            .where(CvAnalysisModel.cv_id == cv_id, _applied_to(job_id, CvModel.user_id))
            .limit(1)
        )
        async with self._db.session() as s:
            raw = await s.scalar(stmt)
            return _to_domain(raw) if raw else None

    async def find_cv_file_info(self, cv_id: str) -> CvFileInfo | None:
        stmt = select(CvModel).where(CvModel.id == cv_id, CvModel.deleted_at.is_(None)).limit(1)
        async with self._db.session() as s:
            raw = await s.scalar(stmt)
            if raw is None:
                return None
            return CvFileInfo(
                cv_id=raw.id,
                user_id=raw.user_id,
                file_key=raw.file_key,
                mime_type=raw.mime_type,
                file_type=str(raw.file_type.value),
            )

    async def save(self, analysis: CvAnalysis) -> CvAnalysis:
        values = _to_persistence(analysis)
        now = utcnow()
        stmt = (
            insert(CvAnalysisModel)
            .values(id=analysis.id, cv_id=analysis.cv_id, created_at=now, updated_at=now, **values)
            .on_conflict_do_update(
                index_elements=[CvAnalysisModel.cv_id], set_={**values, "updated_at": now}
            )
            .returning(CvAnalysisModel)
        )
        async with self._db.transaction() as s:
            raw = await s.scalar(stmt)
            assert raw is not None
            return _to_domain(raw)

    async def claim_pending_cv_ids(self, limit: int, stale_after_ms: float) -> list[str]:
        """Selects AND marks in one transaction. A CV with no analysis row gets one
        created (PENDING); a stale or unclaimed PENDING/FAILED row gets its claim
        time bumped. All or nothing for the whole batch."""
        stale_threshold = utcnow() - timedelta(milliseconds=stale_after_ms)
        # One analysis row per CV at most (unique cvId), so the outer join keeps
        # one row per CV: no analysis yet, or a PENDING/FAILED one not claimed
        # (or claimed too long ago).
        no_analysis = CvAnalysisModel.id.is_(None)
        claimable_analysis = CvAnalysisModel.status.in_(_RECLAIMABLE) & (
            CvAnalysisModel.processing_started_at.is_(None)
            | (CvAnalysisModel.processing_started_at < stale_threshold)
        )
        stmt = (
            select(CvModel.id, CvAnalysisModel.cv_id)
            .outerjoin(CvAnalysisModel, CvAnalysisModel.cv_id == CvModel.id)
            .where(CvModel.deleted_at.is_(None), no_analysis | claimable_analysis)
            .order_by(CvModel.created_at.asc())
            .limit(limit)
        )
        async with self._db.transaction() as s:
            candidates = (await s.execute(stmt)).all()
            if not candidates:
                return []
            now = utcnow()
            to_create = [cv_id for cv_id, analysis_cv_id in candidates if analysis_cv_id is None]
            to_claim = [cv_id for cv_id, analysis_cv_id in candidates if analysis_cv_id is not None]
            if to_create:
                await s.execute(
                    insert(CvAnalysisModel),
                    [
                        {
                            "id": str(uuid.uuid4()),
                            "cv_id": cv_id,
                            "status": CvAnalysisStatusColumn.PENDING,
                            "skills": [],
                            "education": [],
                            "processing_started_at": now,
                            "created_at": now,
                            "updated_at": now,
                        }
                        for cv_id in to_create
                    ],
                )
            if to_claim:
                await s.execute(
                    update(CvAnalysisModel)
                    .where(CvAnalysisModel.cv_id.in_(to_claim))
                    .values(processing_started_at=now, updated_at=now)
                )
            return [cv_id for cv_id, _ in candidates]

    async def search_candidate_pool(
        self, filters: CandidateSearchFilters
    ) -> list[CandidateSearchResult]:
        """Only CVs with a COMPLETED analysis: a CV becomes searchable shortly after
        upload, once the listener or the cron catches up. ``filters.job_id`` scopes
        the pool to that job's applicants."""
        has_matching_cv = (
            exists()
            .where(CvModel.user_id == UserModel.id, *_searchable_cv(filters))
            .where(CvAnalysisModel.cv_id == CvModel.id)
        )
        users_stmt = (
            select(UserModel.id, UserModel.email, ProfileModel.full_name, ProfileModel.headline)
            .join(RoleModel, RoleModel.id == UserModel.role_id)
            .outerjoin(ProfileModel, ProfileModel.user_id == UserModel.id)
            .where(
                RoleModel.name == _CANDIDATE_ROLE,
                UserModel.status == UserStatus.ACTIVE,
                _applied_to(filters.job_id, UserModel.id),
                has_matching_cv,
            )
            .limit(filters.limit)
        )
        async with self._db.session() as s:
            users = (await s.execute(users_stmt)).all()
            best = await self._best_cvs(s, [row.id for row in users], filters)
        return [
            result
            for row in users
            if (result := _to_search_result(row, best.get(row.id))) is not None
        ]

    async def find_candidate_by_user_id(
        self, user_id: str, job_id: str
    ) -> CandidateSearchResult | None:
        """Scoped like ``search_candidate_pool``: ``None`` for a real candidate who
        simply never applied to this job, so get_candidate cannot look up an
        arbitrary candidate outside the recruiter's applicant pool."""
        user_stmt = (
            select(UserModel.id, UserModel.email, ProfileModel.full_name, ProfileModel.headline)
            .join(RoleModel, RoleModel.id == UserModel.role_id)
            .outerjoin(ProfileModel, ProfileModel.user_id == UserModel.id)
            .where(
                UserModel.id == user_id,
                RoleModel.name == _CANDIDATE_ROLE,
                _applied_to(job_id, UserModel.id),
            )
            .limit(1)
        )
        async with self._db.session() as s:
            row = (await s.execute(user_stmt)).first()
            if row is None:
                return None
            best = await self._best_cvs(s, [row.id], None)
        return _to_search_result(row, best.get(row.id))

    @staticmethod
    async def _best_cvs(
        s: Any, user_ids: list[str], filters: CandidateSearchFilters | None
    ) -> dict[str, tuple[CvModel, CvAnalysisModel]]:
        """Each user's most recently updated searchable CV with its analysis (the
        ``cvs: { take: 1, orderBy: { updatedAt: 'desc' } }`` include)."""
        if not user_ids:
            return {}
        stmt = (
            select(CvModel, CvAnalysisModel)
            .join(CvAnalysisModel, CvAnalysisModel.cv_id == CvModel.id)
            .where(CvModel.user_id.in_(user_ids), *_searchable_cv(filters))
            .order_by(CvModel.user_id, CvModel.updated_at.desc())
            .distinct(CvModel.user_id)
        )
        return {cv.user_id: (cv, analysis) for cv, analysis in (await s.execute(stmt)).all()}


def _to_search_result(
    user: Any, best: tuple[CvModel, CvAnalysisModel] | None
) -> CandidateSearchResult | None:
    if best is None:
        return None
    cv, analysis = best
    return CandidateSearchResult(
        candidate_id=user.id,
        full_name=user.full_name if user.full_name is not None else user.email,
        headline=user.headline,
        cv_id=cv.id,
        skills=list(analysis.skills or []),
        experience_years=analysis.experience_years,
        education=list(analysis.education or []),
        summary=analysis.summary,
    )
