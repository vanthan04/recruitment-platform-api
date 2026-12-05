"""Raw table access for ``companies`` (the counterpart of CompanyPrismaRepository).

Returns ORM rows; CompanyInfraRepository maps them to the domain entity."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ColumnElement, delete, func, select, update

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import CompanyModel, UserModel
from app.common.utils.time import utcnow


class CompanySqlAlchemyRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def _first(self, *conditions: ColumnElement[bool]) -> CompanyModel | None:
        async with self._db.session() as s:
            return (await s.scalars(select(CompanyModel).where(*conditions).limit(1))).first()

    async def find_by_id(self, id: str) -> CompanyModel | None:
        return await self._first(CompanyModel.id == id, CompanyModel.deleted_at.is_(None))

    async def find_by_slug(self, slug: str) -> CompanyModel | None:
        return await self._first(CompanyModel.slug == slug, CompanyModel.deleted_at.is_(None))

    async def find_by_owner_id(self, owner_id: str) -> CompanyModel | None:
        return await self._first(
            CompanyModel.owner_id == owner_id, CompanyModel.deleted_at.is_(None)
        )

    async def find_many_by_ids(self, ids: list[str]) -> list[CompanyModel]:
        stmt = select(CompanyModel).where(
            CompanyModel.id.in_(ids), CompanyModel.deleted_at.is_(None)
        )
        async with self._db.session() as s:
            return list((await s.scalars(stmt)).all())

    async def exists_by_slug(self, slug: str) -> bool:
        # Soft-deleted companies included: the slug column is unique table-wide.
        async with self._db.session() as s:
            found = await s.scalar(select(CompanyModel.id).where(CompanyModel.slug == slug))
        return found is not None

    async def find_all_paginated(
        self, skip: int, take: int, conditions: list[ColumnElement[bool]]
    ) -> tuple[list[CompanyModel], int]:
        stmt = (
            select(CompanyModel)
            .where(*conditions)
            .order_by(CompanyModel.created_at.desc())
            .offset(skip)
            .limit(take)
        )
        count = select(func.count()).select_from(CompanyModel).where(*conditions)
        async with self._db.session() as s:
            rows = list((await s.scalars(stmt)).all())
            total = int((await s.execute(count)).scalar_one())
        return rows, total

    @staticmethod
    def _new_row(data: dict[str, Any]) -> CompanyModel:
        now = utcnow()
        return CompanyModel(id=str(uuid.uuid4()), created_at=now, updated_at=now, **data)

    async def create(self, data: dict[str, Any]) -> CompanyModel:
        async with self._db.transaction() as s:
            company = self._new_row(data)
            s.add(company)
            await s.flush()
            return company

    async def create_with_owner_link(self, data: dict[str, Any], owner_id: str) -> CompanyModel:
        """Creates the company and sets the owner's ``users.companyId`` (what job
        creation actually checks) in one transaction. Otherwise a failure between
        the two writes leaves a recruiter with a company they can't post jobs for,
        and can't retry either (find_by_owner_id already finds the orphan)."""
        async with self._db.transaction() as s:
            company = self._new_row(data)
            s.add(company)
            await s.flush()
            result = await s.execute(
                update(UserModel)
                .where(UserModel.id == owner_id)
                .values(company_id=company.id, updated_at=utcnow())
            )
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"User {owner_id} not found")
            return company

    async def update(self, id: str, data: dict[str, Any]) -> CompanyModel:
        async with self._db.transaction() as s:
            company = await s.get(CompanyModel, id)
            if company is None:
                raise RecordNotFoundError(f"Company {id} not found")
            for name, value in data.items():
                setattr(company, name, value)
            company.updated_at = utcnow()
            await s.flush()
            return company

    async def delete(self, id: str) -> None:
        async with self._db.transaction() as s:
            result = await s.execute(delete(CompanyModel).where(CompanyModel.id == id))
            if not result.rowcount:  # type: ignore[attr-defined]
                raise RecordNotFoundError(f"Company {id} not found")
