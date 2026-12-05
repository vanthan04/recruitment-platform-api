"""Port of the NestJS category and skill specs. Both modules have the same
shape, so every test runs once per module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.common.utils.slug import generate_unique_slug
from app.modules.category.application.commands.create_category_command import (
    CreateCategoryCommand,
    CreateCategoryHandler,
)
from app.modules.category.application.commands.delete_category_command import (
    DeleteCategoryCommand,
    DeleteCategoryHandler,
)
from app.modules.category.application.commands.update_category_command import (
    UpdateCategoryCommand,
    UpdateCategoryHandler,
)
from app.modules.category.application.queries.list_categories_query import (
    ListCategoriesHandler,
    ListCategoriesQuery,
)
from app.modules.category.domain.entities.category import Category
from app.modules.category.domain.exceptions.category_exceptions import (
    CategoryInUseException,
    CategoryNotFoundException,
)
from app.modules.category.domain.repositories.category_repository import ICategoryRepository
from app.modules.skill.application.commands.create_skill_command import (
    CreateSkillCommand,
    CreateSkillHandler,
)
from app.modules.skill.application.commands.delete_skill_command import (
    DeleteSkillCommand,
    DeleteSkillHandler,
)
from app.modules.skill.application.commands.update_skill_command import (
    UpdateSkillCommand,
    UpdateSkillHandler,
)
from app.modules.skill.application.queries.list_skills_query import (
    ListSkillsHandler,
    ListSkillsQuery,
)
from app.modules.skill.domain.entities.skill import Skill
from app.modules.skill.domain.exceptions.skill_exceptions import (
    SkillInUseException,
    SkillNotFoundException,
)
from app.modules.skill.domain.repositories.skill_repository import ISkillRepository


@dataclass(frozen=True)
class Kind:
    entity: type
    repository: type
    create: tuple[type, type]
    update: tuple[type, type]
    delete: tuple[type, type]
    list: tuple[type, type]
    not_found: type
    in_use: type


KINDS = {
    "category": Kind(
        Category,
        ICategoryRepository,
        (CreateCategoryCommand, CreateCategoryHandler),
        (UpdateCategoryCommand, UpdateCategoryHandler),
        (DeleteCategoryCommand, DeleteCategoryHandler),
        (ListCategoriesQuery, ListCategoriesHandler),
        CategoryNotFoundException,
        CategoryInUseException,
    ),
    "skill": Kind(
        Skill,
        ISkillRepository,
        (CreateSkillCommand, CreateSkillHandler),
        (UpdateSkillCommand, UpdateSkillHandler),
        (DeleteSkillCommand, DeleteSkillHandler),
        (ListSkillsQuery, ListSkillsHandler),
        SkillNotFoundException,
        SkillInUseException,
    ),
}


@pytest.fixture(params=list(KINDS))
def kind(request: pytest.FixtureRequest) -> Kind:
    return KINDS[request.param]


async def _echo(item: Any) -> Any:
    return item


@pytest.fixture
def repo(kind: Kind) -> AsyncMock:
    mock = create_autospec(kind.repository, instance=True)
    mock.exists_by_slug.return_value = False
    mock.save.side_effect = _echo
    mock.update.side_effect = _echo
    mock.count_referencing_jobs.return_value = 0
    return mock


def make(kind: Kind, **overrides: Any) -> Any:
    fields = {"id": "item-1", "name": "Information Technology", "slug": "information-technology"}
    fields.update(overrides)
    return kind.entity(**fields)


class TestCreate:
    async def test_slugifies_and_saves(self, kind: Kind, repo: AsyncMock) -> None:
        command, handler = kind.create
        result = await handler(repo).execute(command("Information Technology"))
        assert (result.name, result.slug) == ("Information Technology", "information-technology")
        repo.save.assert_awaited_once()

    async def test_strips_diacritics(self, kind: Kind, repo: AsyncMock) -> None:
        command, handler = kind.create
        result = await handler(repo).execute(command("Công nghệ Thông tin"))
        assert result.slug == "cong-nghe-thong-tin"

    async def test_keeps_incrementing_the_suffix(self, kind: Kind, repo: AsyncMock) -> None:
        taken = {"react", "react-2", "react-3"}
        repo.exists_by_slug.side_effect = lambda slug: slug in taken
        command, handler = kind.create
        result = await handler(repo).execute(command("React"))
        assert result.slug == "react-4"


class TestUpdate:
    async def test_not_found(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = None
        command, handler = kind.update
        with pytest.raises(kind.not_found):
            await handler(repo).execute(command("item-1", "New"))
        repo.update.assert_not_called()

    async def test_renames_and_keeps_the_slug(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = make(kind)
        command, handler = kind.update
        result = await handler(repo).execute(command("item-1", "Software Engineering"))
        assert (result.name, result.slug) == ("Software Engineering", "information-technology")
        repo.update.assert_awaited_once()

    async def test_missing_name_changes_nothing(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = make(kind)
        command, handler = kind.update
        result = await handler(repo).execute(command("item-1", None))
        assert result.name == "Information Technology"


class TestDelete:
    async def test_not_found(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = None
        command, handler = kind.delete
        with pytest.raises(kind.not_found):
            await handler(repo).execute(command("item-1"))
        repo.delete.assert_not_called()

    async def test_deletes_when_unused(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = make(kind)
        command, handler = kind.delete
        await handler(repo).execute(command("item-1"))
        repo.delete.assert_awaited_once_with("item-1")

    async def test_refuses_while_jobs_use_it(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_by_id.return_value = make(kind)
        repo.count_referencing_jobs.return_value = 3
        command, handler = kind.delete
        with pytest.raises(kind.in_use) as error:
            await handler(repo).execute(command("item-1"))
        assert "still used by 3 job(s)" in str(error.value)
        repo.delete.assert_not_called()


class TestList:
    async def test_maps_every_item(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_all.return_value = [make(kind), make(kind, id="item-2", name="B", slug="b")]
        query, handler = kind.list
        result = await handler(repo).execute(query())
        assert [r.id for r in result] == ["item-1", "item-2"]

    async def test_empty(self, kind: Kind, repo: AsyncMock) -> None:
        repo.find_all.return_value = []
        query, handler = kind.list
        assert await handler(repo).execute(query()) == []


async def test_generate_unique_slug_with_an_empty_base() -> None:
    # Same as NestJS: a name with no [a-z0-9] at all gives an empty slug.
    async def never(_: str) -> bool:
        return False

    assert await generate_unique_slug("!!!", never) == ""
