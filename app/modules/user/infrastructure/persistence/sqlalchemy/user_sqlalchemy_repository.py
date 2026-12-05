from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.database.database import Database
from app.common.database.errors import RecordNotFoundError
from app.common.database.models import ProfileModel, RoleModel, UserModel
from app.common.enums.user_role import UserRole
from app.common.enums.user_status import UserStatus
from app.common.utils.pagination import normalize_pagination
from app.common.utils.time import utcnow
from app.modules.user.domain.entities.user import User
from app.modules.user.domain.repositories.user_repository import (
    UNSET,
    IUserRepository,
    PaginatedUsers,
    ProfilePatch,
    UserPatch,
)
from app.modules.user.infrastructure.persistence.mappers.user_mapper import UserMapper

_WITH_RELATIONS = (selectinload(UserModel.profile), selectinload(UserModel.role_ref))

_PROFILE_FIELDS = (
    "full_name",
    "phone_number",
    "gender",
    "birth_date",
    "avatar_url",
    "headline",
    "summary",
)


def _set_fields(patch: ProfilePatch) -> dict[str, Any]:
    return {f: getattr(patch, f) for f in _PROFILE_FIELDS if getattr(patch, f) is not UNSET}


class UserSqlAlchemyRepository(IUserRepository):
    def __init__(self, db: Database) -> None:
        self._db = db

    async def _find_one(self, *conditions: Any) -> User | None:
        async with self._db.session() as s:
            stmt = select(UserModel).where(*conditions).options(*_WITH_RELATIONS)
            return UserMapper.to_domain((await s.scalars(stmt)).first())

    async def find_by_email(self, email: str) -> User | None:
        return await self._find_one(UserModel.email == email)

    async def find_by_id(self, id: str) -> User | None:
        return await self._find_one(UserModel.id == id)

    async def find_by_id_with_profile(self, id: str) -> User | None:
        return await self._find_one(UserModel.id == id)

    async def find_many_by_ids_with_profile(self, ids: list[str]) -> list[User]:
        if not ids:
            return []
        async with self._db.session() as s:
            stmt = select(UserModel).where(UserModel.id.in_(ids)).options(*_WITH_RELATIONS)
            return [UserMapper.to_domain(u) for u in (await s.scalars(stmt)).all()]  # type: ignore[misc]

    async def find_by_google_id(self, google_id: str) -> User | None:
        return await self._find_one(UserModel.google_id == google_id)

    async def find_by_facebook_id(self, facebook_id: str) -> User | None:
        return await self._find_one(UserModel.facebook_id == facebook_id)

    async def exists_by_email(self, email: str) -> bool:
        async with self._db.session() as s:
            stmt = select(UserModel.id).where(UserModel.email == email)
            return (await s.scalars(stmt)).first() is not None

    async def _role_id(self, s: AsyncSession, role: UserRole) -> str:
        # The role is connected by its unique name, so callers never need its id.
        role_id = (
            await s.scalars(select(RoleModel.id).where(RoleModel.name == role.value))
        ).first()
        if role_id is None:
            raise RecordNotFoundError(f"Role {role.value} does not exist (run the RBAC seed)")
        return role_id

    async def save(self, data: UserPatch) -> User:
        async with self._db.transaction() as s:
            if data.id:
                user = await self._update(s, data)
            else:
                user = await self._create(s, data)
            await s.flush()
            stmt = select(UserModel).where(UserModel.id == user.id).options(*_WITH_RELATIONS)
            fresh = (await s.scalars(stmt.execution_options(populate_existing=True))).one()
            return UserMapper.to_domain(fresh)  # type: ignore[return-value]

    async def _update(self, s: AsyncSession, data: UserPatch) -> UserModel:
        stmt = select(UserModel).where(UserModel.id == data.id).options(*_WITH_RELATIONS)
        user = (await s.scalars(stmt)).first()
        if user is None:
            raise RecordNotFoundError(f"User {data.id} not found")
        if data.email is not UNSET and data.email is not None:
            user.email = data.email
        if data.password is not UNSET:
            user.password = data.password
        if data.role:
            user.role_id = await self._role_id(s, data.role)
        # `is not UNSET` (not truthiness) so unrelated saves never null out a linked account.
        if data.google_id is not UNSET:
            user.google_id = data.google_id
        if data.facebook_id is not UNSET:
            user.facebook_id = data.facebook_id
        if data.status:
            user.status = data.status
        if data.profile:
            if user.profile is None:
                fields = _set_fields(data.profile)
                fields["full_name"] = fields.get("full_name") or ""
                user.profile = ProfileModel(id=str(uuid.uuid4()), user_id=user.id, **fields)
            else:
                for name, value in _set_fields(data.profile).items():
                    if name == "full_name" and value is None:
                        continue  # NOT NULL column; Prisma ignored `undefined` here
                    setattr(user.profile, name, value)
                user.profile.updated_at = utcnow()
        user.updated_at = utcnow()
        return user

    async def _create(self, s: AsyncSession, data: UserPatch) -> UserModel:
        role = data.role or UserRole.CANDIDATE
        profile = data.profile or ProfilePatch()
        user_id = str(uuid.uuid4())
        user = UserModel(
            id=user_id,
            email=data.email,
            password=data.password or None,
            google_id=data.google_id or None,
            facebook_id=data.facebook_id or None,
            role_id=await self._role_id(s, role),
            status=data.status or UserStatus.PENDING,
        )
        user.profile = ProfileModel(
            id=str(uuid.uuid4()),
            user_id=user_id,
            full_name=profile.full_name or "",
            phone_number=profile.phone_number or None,
            gender=profile.gender or None,
            headline=profile.headline or None,
            summary=profile.summary or None,
        )
        s.add(user)
        return user

    async def update_profile(self, user_id: str, profile: ProfilePatch) -> None:
        async with self._db.transaction() as s:
            row = (
                await s.scalars(select(ProfileModel).where(ProfileModel.user_id == user_id))
            ).first()
            if row is None:
                raise RecordNotFoundError(f"Profile of user {user_id} not found")
            for name, value in _set_fields(profile).items():
                setattr(row, name, value)
            row.updated_at = utcnow()
            user = await s.get(UserModel, user_id)
            if user is not None:
                user.updated_at = utcnow()

    async def count_active_admins(self) -> int:
        stmt = (
            select(func.count())
            .select_from(UserModel)
            .join(RoleModel, RoleModel.id == UserModel.role_id)
            .where(UserModel.status == UserStatus.ACTIVE, RoleModel.name == UserRole.ADMIN.value)
        )
        async with self._db.session() as s:
            return int((await s.execute(stmt)).scalar_one())

    async def find_all_paginated(self, page: int, limit: int) -> PaginatedUsers:
        normalized = normalize_pagination(page, limit)
        async with self._db.session() as s:
            stmt = (
                select(UserModel)
                .options(*_WITH_RELATIONS)
                .order_by(UserModel.created_at.desc())
                .offset(normalized.skip)
                .limit(normalized.limit)
            )
            users = (await s.scalars(stmt)).all()
            total = (await s.execute(select(func.count()).select_from(UserModel))).scalar_one()
        return PaginatedUsers(
            users=[UserMapper.to_domain(u) for u in users],  # type: ignore[misc]
            total=int(total),
        )
