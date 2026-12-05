"""Translation of a raw provider SDK error (Anthropic/OpenAI/Google, whichever
``build_chat_model`` built) into one of this module's exceptions — used by
every agent/service that calls a chat model.

Duck-typed on the error's class names and status attribute rather than on any
one SDK's classes: three SDKs are in play. The real error is logged server-side
only; the client only ever sees the fixed message of the exception (503).
"""

from __future__ import annotations

import logging

from app.modules.ai.domain.exceptions.ai_exceptions import AiProviderException, AiTimeoutException

_TIMEOUT_ERROR_NAMES = frozenset(
    {
        "TimeoutError",  # builtins / asyncio
        "APITimeoutError",  # anthropic, openai
        "APIConnectionTimeoutError",
        "TimeoutException",  # httpx (ReadTimeout, ConnectTimeout, ...)
        "DeadlineExceeded",  # google api_core
    }
)


def _status_of(error: BaseException) -> int | None:
    for attribute in ("status_code", "status", "code"):
        value = getattr(error, attribute, None)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def translate_provider_error(error: BaseException, logger: logging.Logger) -> Exception:
    if any(cls.__name__ in _TIMEOUT_ERROR_NAMES for cls in type(error).__mro__):
        logger.error("AI provider request timed out: %s", error)
        return AiTimeoutException()
    status = _status_of(error)
    if status is not None:
        logger.error("AI provider API error (status %s): %s", status, error)
        return AiProviderException()
    logger.error("Unexpected error calling AI provider: %s", error, exc_info=error)
    return AiProviderException()
