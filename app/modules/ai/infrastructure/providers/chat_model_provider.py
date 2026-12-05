"""One chat model per AI capability.

Every agent/service depends on LangChain's ``BaseChatModel``, never on a
concrete class: each capability picks its own provider/model through its own
pair of variables (``<CAPABILITY>_AI_PROVIDER`` / ``<CAPABILITY>_AI_MODEL``), so
matching can run on Claude while screening runs on GPT without touching any
service code. The container keys below are the counterparts of the NestJS DI
tokens.
"""

from __future__ import annotations

import logging
from typing import Any, Literal, NoReturn

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import RunnableLambda

from app.common.config.settings import Settings

logger = logging.getLogger("ChatModelProvider")

MATCHING_CHAT_MODEL = "MATCHING_CHAT_MODEL"
CV_ANALYSIS_CHAT_MODEL = "CV_ANALYSIS_CHAT_MODEL"
SCREENING_CHAT_MODEL = "SCREENING_CHAT_MODEL"
SKILL_SUGGESTION_CHAT_MODEL = "SKILL_SUGGESTION_CHAT_MODEL"
JOB_DRAFT_CHAT_MODEL = "JOB_DRAFT_CHAT_MODEL"

AiCapability = Literal["MATCHING", "CV_ANALYSIS", "SCREENING", "SKILL_SUGGESTION", "JOB_DRAFT"]

DEFAULT_MODEL_BY_PROVIDER: dict[str, str] = {
    "anthropic": "claude-sonnet-5",
    "openai": "gpt-5.1",
    "google": "gemini-3-pro",
}

_API_KEY_SETTING = {
    "anthropic": "anthropic_api_key",
    "openai": "openai_api_key",
    "google": "google_api_key",
}


def resolve_provider(settings: Settings, capability: AiCapability) -> str:
    return str(getattr(settings, f"{capability.lower()}_ai_provider", None) or "google")


def resolve_model_name(settings: Settings, capability: AiCapability) -> str:
    """The capability's model: its ``*_AI_MODEL``, else the provider's default.
    A blank ``*_AI_MODEL`` (``KEY=``) means "the provider's default" too."""
    provider = resolve_provider(settings, capability)
    override = getattr(settings, f"{capability.lower()}_ai_model", None)
    return (
        override or DEFAULT_MODEL_BY_PROVIDER.get(provider) or DEFAULT_MODEL_BY_PROVIDER["google"]
    )


class UnavailableChatModel:
    """Stands in for a capability whose model cannot be built (e.g. no API key):
    building it must not take the whole app down at boot, only fail the one AI
    call that needs it. Same rule as every other optional AI variable."""

    def __init__(self, capability: AiCapability, reason: str) -> None:
        self.message = f"AI capability {capability} is not available: {reason}"

    def bind_tools(self, *_args: Any, **_kwargs: Any) -> RunnableLambda[Any, Any]:
        message = self.message

        async def fail(_input: Any) -> NoReturn:
            raise RuntimeError(message)

        return RunnableLambda(fail)


def build_chat_model(settings: Settings, capability: AiCapability) -> BaseChatModel:
    """The chat model of one capability, e.g. ``build_chat_model(settings,
    "SCREENING")`` reads SCREENING_AI_PROVIDER/SCREENING_AI_MODEL and the
    provider's API key. AI_TEMPERATURE, AI_REQUEST_TIMEOUT_MS and
    AI_MAX_RESPONSE_TOKENS are shared by every capability."""
    provider = resolve_provider(settings, capability)
    model = resolve_model_name(settings, capability)
    temperature = settings.ai_temperature
    timeout_seconds = settings.ai_request_timeout_ms / 1000
    max_tokens = settings.ai_max_response_tokens
    key_setting = _API_KEY_SETTING.get(provider, "anthropic_api_key")
    api_key = getattr(settings, key_setting)

    if not api_key:
        reason = f"{key_setting.upper()} is not set"
        logger.warning(
            "%s chat model (%s) could not be constructed — this capability will fail at "
            "call time until configured: %s",
            capability,
            provider,
            reason,
        )
        return UnavailableChatModel(capability, reason)  # type: ignore[return-value]

    try:
        if provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                api_key=api_key,
                model=model,
                temperature=temperature,
                timeout=timeout_seconds,
                max_tokens=max_tokens,  # type: ignore[call-arg]
            )
        if provider == "google":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                api_key=api_key,
                model=model,
                temperature=temperature,
                max_output_tokens=max_tokens,
            )
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(  # type: ignore[call-arg]
            api_key=api_key,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            default_request_timeout=timeout_seconds,
        )
    except Exception as error:
        logger.warning(
            "%s chat model (%s) could not be constructed — this capability will fail at "
            "call time until configured: %s",
            capability,
            provider,
            error,
        )
        return UnavailableChatModel(capability, str(error))  # type: ignore[return-value]


def chat_model_factory(capability: AiCapability) -> Any:
    """``useFactory`` for one capability's container key."""
    return lambda container: build_chat_model(container.resolve(Settings), capability)
