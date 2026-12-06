"""The ai module's infrastructure and configuration: provider error translation,
per-capability chat models, CV text extraction, the cv.uploaded listener, the
AI settings and the CvAnalysis entity."""

from __future__ import annotations

import io
import logging
from typing import Any

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from pypdf import PdfWriter

from app.modules.ai.domain.entities.cv_analysis import CvAnalysis, normalize_skills
from app.modules.ai.domain.exceptions.ai_exceptions import (
    AiProviderException,
    AiTimeoutException,
)
from app.modules.ai.domain.value_objects.cv_analysis_status import CvAnalysisStatus
from app.modules.ai.infrastructure.listeners.cv_events_listener import CvEventsListener
from app.modules.ai.infrastructure.providers.chat_model_provider import (
    UnavailableChatModel,
    build_chat_model,
    resolve_model_name,
)
from app.modules.ai.infrastructure.providers.provider_error import translate_provider_error
from app.modules.ai.infrastructure.text_extraction.cv_text_extractor import CvTextExtractor
from app.modules.cv.infrastructure.events.cv_uploaded_event import CvUploadedEvent
from tests.factories import make_settings

FAKE_KEY = "not-a-real-key"
LOGGER = logging.getLogger("test")


# ─── translate_provider_error ────────────────────────────────


class APITimeoutError(Exception):
    """Named like the anthropic/openai SDKs' timeout class."""


class TimeoutException(Exception):
    """httpx's timeout base class."""


class ReadTimeout(TimeoutException):
    pass


class TestTranslateProviderError:
    @pytest.mark.parametrize("error", [TimeoutError(), APITimeoutError("t"), ReadTimeout("t")])
    def test_timeouts_become_ai_timeout(self, error: Exception) -> None:
        assert isinstance(translate_provider_error(error, LOGGER), AiTimeoutException)

    @pytest.mark.parametrize("attribute", ["status_code", "status", "code"])
    def test_http_errors_become_ai_provider_error(self, attribute: str) -> None:
        error = Exception("boom")
        setattr(error, attribute, 500)
        translated = translate_provider_error(error, LOGGER)
        assert type(translated) is AiProviderException
        assert translated.message == "The AI provider request failed"

    def test_anything_else_becomes_ai_provider_error(self) -> None:
        assert type(translate_provider_error(ValueError("x"), LOGGER)) is AiProviderException

    def test_a_boolean_status_is_not_a_status(self) -> None:
        error = Exception("x")
        error.code = True  # type: ignore[attr-defined]
        assert type(translate_provider_error(error, LOGGER)) is AiProviderException


# ─── chat model provider ─────────────────────────────────────


class TestChatModelProvider:
    def test_defaults_to_google_and_its_default_model(self) -> None:
        assert resolve_model_name(make_settings(), "MATCHING") == "gemini-3-pro"

    def test_a_capability_override_wins(self) -> None:
        settings = make_settings(screening_ai_provider="openai", screening_ai_model="gpt-x")
        assert resolve_model_name(settings, "SCREENING") == "gpt-x"
        assert resolve_model_name(settings, "MATCHING") == "gemini-3-pro"

    def test_a_blank_model_means_the_providers_default(self) -> None:
        settings = make_settings(job_draft_ai_provider="anthropic", job_draft_ai_model="")
        assert resolve_model_name(settings, "JOB_DRAFT") == "claude-sonnet-5"

    async def test_a_missing_api_key_yields_a_model_that_fails_at_call_time(self) -> None:
        model = build_chat_model(make_settings(google_api_key=None), "CV_ANALYSIS")
        assert isinstance(model, UnavailableChatModel)
        with pytest.raises(RuntimeError, match="CV_ANALYSIS is not available: GOOGLE_API_KEY"):
            await model.bind_tools([]).ainvoke([])

    @pytest.mark.parametrize(
        ("provider", "key", "cls"),
        [
            ("anthropic", "anthropic_api_key", ChatAnthropic),
            ("openai", "openai_api_key", ChatOpenAI),
            ("google", "google_api_key", ChatGoogleGenerativeAI),
        ],
    )
    def test_builds_the_configured_providers_model(
        self, provider: str, key: str, cls: type
    ) -> None:
        settings = make_settings(
            matching_ai_provider=provider, matching_ai_model="some-model", **{key: FAKE_KEY}
        )
        model: Any = build_chat_model(settings, "MATCHING")
        assert isinstance(model, cls)
        assert "some-model" in str(getattr(model, "model", None) or model.model_name)


# ─── CvTextExtractor ─────────────────────────────────────────


def blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class TestCvTextExtractor:
    async def test_rejects_legacy_doc(self) -> None:
        with pytest.raises(ValueError, match="Legacy .doc files are not supported"):
            await CvTextExtractor().extract_text(b"x", "DOC")

    async def test_rejects_an_unknown_type(self) -> None:
        with pytest.raises(ValueError, match="Unsupported CV file type for analysis: TXT"):
            await CvTextExtractor().extract_text(b"x", "TXT")

    async def test_an_image_only_pdf_has_no_extractable_text(self) -> None:
        with pytest.raises(ValueError, match="No extractable text found"):
            await CvTextExtractor().extract_text(blank_pdf(), "PDF")

    async def test_a_corrupt_docx_fails(self) -> None:
        with pytest.raises(Exception):  # noqa: B017 - whatever mammoth raises
            await CvTextExtractor().extract_text(b"not a zip", "DOCX")


# ─── CvEventsListener ────────────────────────────────────────


class _Service:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[str] = []
        self._error = error

    async def analyze_cv(self, cv_id: str) -> None:
        self.calls.append(cv_id)
        if self._error:
            raise self._error


class TestCvEventsListener:
    async def test_analyzes_the_uploaded_cv(self) -> None:
        service = _Service()
        await CvEventsListener(service).handle_cv_uploaded(  # type: ignore[arg-type]
            CvUploadedEvent(cv_id="cv-1", user_id="u1")
        )
        assert service.calls == ["cv-1"]

    async def test_swallows_a_failure(self) -> None:
        service = _Service(RuntimeError("boom"))
        await CvEventsListener(service).handle_cv_uploaded(  # type: ignore[arg-type]
            CvUploadedEvent(cv_id="cv-1", user_id="u1")
        )
        assert service.calls == ["cv-1"]

    def test_registers_on_cv_uploaded(self) -> None:
        registered: list[tuple[str, Any]] = []

        class Bus:
            def on(self, event: str, listener: Any) -> None:
                registered.append((event, listener))

        CvEventsListener(_Service()).register(Bus())  # type: ignore[arg-type]
        assert [event for event, _ in registered] == ["cv.uploaded"]


# ─── settings ────────────────────────────────────────────────


class TestAiSettings:
    def test_defaults_match_the_nestjs_api(self) -> None:
        s = make_settings()
        assert (
            s.ai_temperature,
            s.ai_request_timeout_ms,
            s.ai_max_response_tokens,
            s.ai_max_candidates,
            s.ai_analysis_batch_size,
            s.ai_analysis_claim_stale_minutes,
            s.ai_throttle_limit,
        ) == (0.2, 30_000, 4096, 30, 20, 5, 10)

    @pytest.mark.parametrize(("raw", "expected"), [("", 10), ("abc", 10), ("0", 10), ("25", 25)])
    def test_throttle_limit_falls_back_like_number_or_10(self, raw: str, expected: int) -> None:
        assert make_settings(ai_throttle_limit=raw).ai_throttle_limit == expected

    def test_a_blank_api_key_means_not_set(self) -> None:
        assert make_settings(anthropic_api_key="").anthropic_api_key is None

    def test_rejects_an_unknown_provider(self) -> None:
        with pytest.raises(ValueError):
            make_settings(matching_ai_provider="mistral")

    def test_rejects_a_temperature_out_of_range(self) -> None:
        with pytest.raises(ValueError):
            make_settings(ai_temperature=1.5)


# ─── CvAnalysis ──────────────────────────────────────────────


class TestCvAnalysis:
    def test_normalize_skills_trims_lowercases_and_dedupes_in_order(self) -> None:
        assert normalize_skills([" NestJS", "docker", "nestjs ", "", "  "]) == ["nestjs", "docker"]

    def test_mark_completed_clears_a_previous_failure(self) -> None:
        analysis = CvAnalysis(cv_id="cv-1")
        analysis.mark_failed("boom")
        assert analysis.status == CvAnalysisStatus.FAILED
        assert not analysis.is_searchable
        analysis.mark_completed(
            summary="s",
            skills=["Go"],
            experience_years=None,
            education=[],
            extracted_text="t",
            model="m",
        )
        assert analysis.is_searchable
        assert (analysis.failure_reason, analysis.skills, analysis.processing_started_at) == (
            None,
            ["go"],
            None,
        )
        assert analysis.analyzed_at is not None
