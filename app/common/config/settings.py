"""Environment configuration of the API process (port of common/config/env.validation.ts).

Same variable names and defaults as the NestJS API, so an existing ``.env``
works unchanged. As there, a blank value (``KEY=`` in a ``.env`` template)
means "not set" for optional variables instead of failing the boot.

Only what the modules ported so far read is declared here; the AI/LLM and
monitoring variables are added with their modules.
(``extra="ignore"`` keeps the boot working while the old ``.env`` still
carries them.)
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
    "turn_urls",
    "turn_secret",
)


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

    # Interview video room (self-hosted WebRTC: media browser-to-browser,
    # signaling over the /rtc socket namespace). STUN is public; TURN is
    # offered only when TURN_URLS and TURN_SECRET (coturn use-auth-secret) are
    # both set. An empty STUN_URLS (``STUN_URLS=``) means no STUN at all.
    room_provider: Literal["p2p"] = "p2p"
    stun_urls: str = "stun:stun.l.google.com:19302"
    turn_urls: str | None = None
    turn_secret: str | None = None
    turn_credential_ttl_seconds: int = Field(3600, ge=60)

    @field_validator(*_OPTIONAL_STRINGS, mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @model_validator(mode="after")
    def _conditional_requirements(self) -> Settings:
        missing: list[str] = []
        if self.node_env == "production" and not self.cors_origin:
            missing.append("CORS_ORIGIN")
        if self.storage_provider == "s3":
            for name in ("s3_region", "s3_bucket", "s3_access_key", "s3_secret_key"):
                if not getattr(self, name):
                    missing.append(name.upper())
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
