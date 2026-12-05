from __future__ import annotations

import logging

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from app.common.cqrs.bus import QueryBus
from app.modules.ai.domain.exceptions.ai_exceptions import InvalidAiOutputException
from app.modules.ai.infrastructure.providers.provider_error import translate_provider_error
from app.modules.ai.prompts.skill_suggestion_prompt import (
    SKILL_SUGGESTION_SYSTEM_PROMPT,
    build_skill_suggestion_user_message,
)
from app.modules.ai.schemas.skill_suggestion_schema import (
    SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME,
    SkillSuggestion,
    submit_skill_suggestions_tool,
)
from app.modules.skill.application.dto.skill_response_dto import SkillResponseDto
from app.modules.skill.application.queries.list_skills_query import ListSkillsQuery

logger = logging.getLogger("SkillSuggestionService")


class SkillSuggestionService:
    """One forced tool call, no agent loop: the only data to look up is the one
    deterministic ListSkillsQuery, so there is nothing for a model to decide to
    fetch. The whole taxonomy is passed in; the model can only "suggest" ids that
    were in it — anything else is dropped, never trusted."""

    def __init__(self, query_bus: QueryBus, chat_model: BaseChatModel) -> None:
        self._queries = query_bus
        self._chat_model = chat_model

    async def suggest_skills(self, title: str | None, description: str) -> list[SkillResponseDto]:
        taxonomy: list[SkillResponseDto] = await self._queries.execute(ListSkillsQuery())
        if not taxonomy:
            return []

        try:
            response = await self._chat_model.bind_tools(
                [submit_skill_suggestions_tool], tool_choice=SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME
            ).ainvoke(
                [
                    SystemMessage(SKILL_SUGGESTION_SYSTEM_PROMPT),
                    HumanMessage(build_skill_suggestion_user_message(title, description, taxonomy)),
                ]
            )
        except Exception as error:
            raise translate_provider_error(error, logger) from error

        call = next(
            (
                c
                for c in getattr(response, "tool_calls", None) or []
                if c["name"] == SUBMIT_SKILL_SUGGESTIONS_TOOL_NAME
            ),
            None,
        )
        if call is None:
            logger.warning("SkillSuggestionService: model did not call submit_skill_suggestions")
            raise InvalidAiOutputException("The AI provider did not submit skill suggestions")
        try:
            suggestion = SkillSuggestion.model_validate(call["args"])
        except ValidationError as error:
            logger.warning("SkillSuggestionService: submission failed schema validation: %s", error)
            raise InvalidAiOutputException() from None

        valid_ids = set(suggestion.skill_ids)
        return [skill for skill in taxonomy if skill.id in valid_ids]
