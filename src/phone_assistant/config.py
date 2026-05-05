from __future__ import annotations
from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Self
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic.networks import AnyHttpUrl, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Environment(StrEnum):
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class VoiceMode(StrEnum):
    CASCADE = "cascade"
    LIVE = "live"


class LLMProvider(StrEnum):
    GEMINI_DEV = "gemini-dev"
    GEMINI_VERTEX = "gemini-vertex"


class Settings(BaseSettings):
    """Single source of truth for runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="PA_",
        env_ignore_empty=True,
        extra="ignore",
    )

    environment: Environment = Environment.DEV
    log_level: LogLevel = LogLevel.INFO
    otel_endpoint: AnyHttpUrl = "http://localhost:4317"
    otel_service_name: str = "phone-assistant"
    otel_trace_sample_ratio: float = Field(default=1.0, ge=0.0, le=1.0)
    otel_metrics_export_interval_ms: int = Field(default=5000, gt=0)

    voice_mode: VoiceMode = VoiceMode.CASCADE
    default_language: str = "de-DE"
    supported_languages: Annotated[tuple[str, ...], NoDecode] = (
        "de-DE",
        "fr-FR",
        "en-US",
    )
    barge_in_enabled: bool = True

    llm_provider: LLMProvider = LLMProvider.GEMINI_DEV
    llm_router_model: str = "gemini-2.5-flash"
    llm_reasoner_model: str = "gemini-2.5-pro"
    live_model: str = "gemini-2.5-flash-native-audio-preview-12-2025"
    stt_model: str = "gemini-2.5-flash"
    tts_model: str = "gemini-2.5-flash-preview-tts"

    gemini_api_key: SecretStr | None = None
    vertex_project: str | None = None
    vertex_location: str = "europe-west4"

    postgres_url: PostgresDsn = "postgresql://postgres:postgres@localhost:5432/pa"
    redis_url: RedisDsn = "redis://localhost:6379/0"
    qdrant_url: AnyHttpUrl = "http://localhost:6333"

    gdpr_mode: bool = False
    max_clarifications: int = Field(default=2, ge=0)
    booking_hold_ttl_seconds: int = Field(default=60, gt=0)

    @field_validator(
        "default_language",
        "llm_router_model",
        "llm_reasoner_model",
        "live_model",
        "otel_service_name",
        "stt_model",
        "tts_model",
        "vertex_location",
    )
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("supported_languages", mode="before")
    @classmethod
    def parse_supported_languages(
        cls,
        value: str | tuple[str, ...] | list[str],
    ) -> tuple[str, ...]:
        if isinstance(value, str):
            languages = tuple(part.strip() for part in value.split(",") if part.strip())
        else:
            languages = tuple(part.strip() for part in value if part.strip())

        if not languages:
            raise ValueError("must contain at least one language")
        return languages

    @model_validator(mode="after")
    def validate_cross_field_rules(self) -> Self:
        if self.llm_provider is LLMProvider.GEMINI_DEV and self.gemini_api_key is None:
            raise ValueError("PA_GEMINI_API_KEY is required for gemini-dev")

        if self.llm_provider is LLMProvider.GEMINI_VERTEX and not self.vertex_project:
            raise ValueError("PA_VERTEX_PROJECT is required for gemini-vertex")

        if self.default_language not in self.supported_languages:
            raise ValueError(
                "PA_DEFAULT_LANGUAGE must be included in PA_SUPPORTED_LANGUAGES"
            )

        if self.gdpr_mode:
            if self.llm_provider is not LLMProvider.GEMINI_VERTEX:
                raise ValueError("PA_GDPR_MODE requires PA_LLM_PROVIDER=gemini-vertex")
            if not self.vertex_location.startswith("europe-"):
                raise ValueError(
                    "PA_VERTEX_LOCATION must be an EU region when PA_GDPR_MODE=true"
                )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached Settings instance, constructing on first call."""
    return Settings()


__all__ = [
    "Environment",
    "LLMProvider",
    "LogLevel",
    "Settings",
    "VoiceMode",
    "get_settings",
]
