from __future__ import annotations

from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from app.modules.skill.domain.entities.skill import Skill


class SkillResponseMapper:
    @staticmethod
    def to_dto(skill: Skill) -> SkillResponseDto:
        return SkillResponseDto(
            id=skill.id,
            name=skill.name,
            slug=skill.slug,
            created_at=skill.created_at,
            updated_at=skill.updated_at,
        )

    @staticmethod
    def to_dto_list(items: list[Skill]) -> list[SkillResponseDto]:
        return [SkillResponseMapper.to_dto(item) for item in items]
