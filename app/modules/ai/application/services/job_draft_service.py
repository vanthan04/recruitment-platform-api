from __future__ import annotations

import logging

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from app.modules.ai.domain.exceptions.ai_exceptions import InvalidAiOutputException
from app.modules.ai.infrastructure.providers.provider_error import translate_provider_error
from app.modules.ai.prompts.job_draft_prompt import (
    JOB_DRAFT_SYSTEM_PROMPT,
    build_job_draft_user_message,
)
from app.modules.ai.schemas.job_draft_schema import (
    SUBMIT_JOB_DRAFT_TOOL_NAME,
    JobDraft,
    submit_job_draft_tool,
)

logger = logging.getLogger("JobDraftService")


class JobDraftService:
    """One forced tool call — pure content generation. Never creates or changes a
    job: the recruiter reviews/edits the draft and posts it through the existing
    POST /jobs."""

    def __init__(self, chat_model: BaseChatModel) -> None:
        self._chat_model = chat_model

    async def draft_job(self, hints: str) -> JobDraft:
        try:
            response = await self._chat_model.bind_tools(
                [submit_job_draft_tool], tool_choice=SUBMIT_JOB_DRAFT_TOOL_NAME
            ).ainvoke(
                [
                    SystemMessage(JOB_DRAFT_SYSTEM_PROMPT),
                    HumanMessage(build_job_draft_user_message(hints)),
                ]
            )
        except Exception as error:
            raise translate_provider_error(error, logger) from error

        call = next(
            (
                c
                for c in getattr(response, "tool_calls", None) or []
                if c["name"] == SUBMIT_JOB_DRAFT_TOOL_NAME
            ),
            None,
        )
        if call is None:
            logger.warning("JobDraftService: model did not call submit_job_draft")
            raise InvalidAiOutputException("The AI provider did not submit a job draft")
        try:
            return JobDraft.model_validate(call["args"])
        except ValidationError as error:
            logger.warning("JobDraftService: submission failed schema validation: %s", error)
            raise InvalidAiOutputException() from None
