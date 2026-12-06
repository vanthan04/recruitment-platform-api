"""Environment configuration of the API process (port of common/config/env.validation.ts).

Same variable names and defaults as the NestJS API, so an existing ``.env``
works unchanged. As there, a blank value (``KEY=`` in a ``.env`` template)
means "not set" for optional variables instead of failing the boot.

The NestJS API's video-room (STUN/TURN, ROOM_PROVIDER) and monitoring
variables are not read: online interviews use a Google Meet link and
monitoring was dropped. (``extra="ignore"`` keeps the boot working while the
old ``.env`` still carries them.)
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_OPTIONAL_STRINGS = (
    "cors_origin",
    "log_level",
    "google_client_id",
    "google_client_secret",
    "google_callback_url",
    "facebook_client_id",
    "facebook_client_secret",
    "facebook_callback_url",
    "s3_region",
    "s3_bucket",
    "s3_access_key",
    "s3_secret_key",
    "s3_endpoint",
    "s3_public_url_base",
    "supabase_project_ref",
    "supabase_s3_region",
    "supabase_s3_access_key",
    "supabase_s3_secret_key",
    "supabase_storage_bucket",
    "supabase_public_url_base",
    "matching_ai_model",
    "cv_analysis_ai_model",
    "screening_ai_model",
    "skill_suggestion_ai_model",
    "job_draft_ai_model",
    "anthropic_api_key",
    "openai_api_key",
    "google_api_key",
)

AiProvider = Literal["anthropic", "openai", "google"]
_DEFAULT_AI_THROTTLE_LIMIT = 10
_DEFAULT_GENERIC_UPLOAD_MAX_FILE_SIZE = 5 * 1024 * 1024


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    node_env: Literal["development", "production", "test"] = "development"
    port: int = 8080
    api_prefix: str = "api/v1"
    database_url: str
    # Optional in dev (reflects any origin) but required in production.
    cors_origin: str | None = None
    log_level: Literal["fatal", "error", "warn", "info", "debug", "trace", "silent"] | None = None

    jwt_secret: str
    jwt_expiration: str
    jwt_refresh_secret: str
    jwt_refresh_expiration: str

    # Distributed rate limiting + login lockout both depend on it.
    redis_url: str
    global_throttle_limit: int = 60
    # Per-route limit for the brute-force-sensitive auth routes.
    auth_throttle_limit: int = 5
    login_lockout_max_attempts: int = 10
    login_lockout_window_seconds: int = 900
    login_lockout_duration_seconds: int = 900

    mail_host: str
    mail_port: int
    mail_user: str
    mail_pass: str
    mail_from: str

    frontend_url: str = "http://localhost:3000"

    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_callback_url: str | None = None
    facebook_client_id: str | None = None
    facebook_client_secret: str | None = None
    facebook_callback_url: str | None = None

    storage_provider: Literal["s3", "supabase"] = "s3"
    s3_region: str | None = None
    s3_bucket: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_endpoint: str | None = None
    s3_force_path_style: bool = False
    s3_public_url_base: str | None = None
    supabase_project_ref: str | None = None
    supabase_s3_region: str | None = None
    supabase_s3_access_key: str | None = None
    supabase_s3_secret_key: str | None = None
    supabase_storage_bucket: str | None = None
    supabase_public_url_base: str | None = None

    cv_max_file_size: int = Field(10 * 1024 * 1024)
    # POST /files/upload (avatars, company logos, chat attachments). The NestJS
    # API read it straight from process.env, outside its Joi schema.
    generic_upload_max_file_size: int = _DEFAULT_GENERIC_UPLOAD_MAX_FILE_SIZE

    # AI (LLM) capabilities. Each picks its own provider/model independently
    # (e.g. matching on Claude while screening runs on GPT); a blank model
    # means that provider's default. A capability's API key always comes from
    # the provider-keyed variable. All optional, so the app boots without
    # them; a capability that is not configured fails when it is called.
    matching_ai_provider: AiProvider = "google"
    matching_ai_model: str | None = None
    cv_analysis_ai_provider: AiProvider = "google"
    cv_analysis_ai_model: str | None = None
    screening_ai_provider: AiProvider = "google"
    screening_ai_model: str | None = None
    skill_suggestion_ai_provider: AiProvider = "google"
    skill_suggestion_ai_model: str | None = None
    job_draft_ai_provider: AiProvider = "google"
    job_draft_ai_model: str | None = None
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    google_api_key: str | None = None
    # Shared across every capability; only provider/model differ per capability.
    ai_temperature: float = Field(0.2, ge=0, le=1)
    ai_request_timeout_ms: float = 30_000
    ai_max_response_tokens: int = 4096
    # Upper bound on how many deterministically-filtered candidates are ever
    # sent to the LLM for one matching request.
    ai_max_candidates: int = 30
    # Safety-net cron batch size (see AnalyzePendingCvsCron).
    ai_analysis_batch_size: int = 20
    # How long a claimed-but-unfinished CV analysis is left alone before the
    # cron re-claims it; well above AI_REQUEST_TIMEOUT_MS.
    ai_analysis_claim_stale_minutes: float = 5
    # Requests per minute per client on the AI routes (each one is a paid LLM call).
    ai_throttle_limit: int = _DEFAULT_AI_THROTTLE_LIMIT

    @field_validator(*_OPTIONAL_STRINGS, mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("generic_upload_max_file_size", mode="before")
    @classmethod
    def _generic_upload_max_file_size(cls, value: object) -> object:
        # `parseInt(process.env.X || '5242880', 10)`: blank means the default.
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_GENERIC_UPLOAD_MAX_FILE_SIZE
        return value

    @field_validator("ai_throttle_limit", mode="before")
    @classmethod
    def _ai_throttle_limit(cls, value: object) -> object:
        # `Number(process.env.AI_THROTTLE_LIMIT) || 10`: blank, unparsable or 0 -> 10.
        try:
            parsed = float(str(value).strip())
        except ValueError:
            return _DEFAULT_AI_THROTTLE_LIMIT
        if parsed != parsed or parsed == 0:  # NaN or 0
            return _DEFAULT_AI_THROTTLE_LIMIT
        return int(parsed)

    @model_validator(mode="after")
    def _conditional_requirements(self) -> Settings:
        missing: list[str] = []
        if self.node_env == "production" and not self.cors_origin:
            missing.append("CORS_ORIGIN")
        if self.storage_provider == "s3":
            for name in ("s3_region", "s3_bucket"):
                if not getattr(self, name):
                    missing.append(name.upper())
            # The keys are optional as a pair: without them boto3 uses its
            # default credential chain (e.g. the EC2 instance role). Only one
            # of the two is a typo, not a choice.
            if bool(self.s3_access_key) != bool(self.s3_secret_key):
                missing.append("S3_SECRET_KEY" if self.s3_access_key else "S3_ACCESS_KEY")
        else:
            for name in (
                "supabase_project_ref",
                "supabase_s3_region",
                "supabase_s3_access_key",
                "supabase_s3_secret_key",
                "supabase_storage_bucket",
            ):
                if not getattr(self, name):
                    missing.append(name.upper())
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        return self

    @property
    def is_production(self) -> bool:
        return self.node_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
