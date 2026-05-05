from __future__ import annotations

import pytest
from pydantic import ValidationError

from phone_assistant.config import LLMProvider, Settings


def test_settings_load_demo_defaults() -> None:
    settings = Settings(_env_file=None, gemini_api_key="test-gemini-api-key")

    assert settings.llm_provider is LLMProvider.GEMINI_DEV
    assert settings.llm_router_model == "gemini-2.5-flash"
    assert settings.llm_reasoner_model == "gemini-2.5-pro"
    assert settings.otel_service_name == "phone-assistant"
    assert settings.otel_trace_sample_ratio == 1.0
    assert settings.otel_metrics_export_interval_ms == 5000
    assert settings.stt_model == "gemini-2.5-flash"
    assert settings.tts_model == "gemini-2.5-flash-preview-tts"
    assert settings.supported_languages == ("de-DE", "fr-FR", "en-US")


def test_settings_require_gemini_key_for_gemini_dev(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PA_GEMINI_API_KEY", raising=False)

    with pytest.raises(ValidationError, match="PA_GEMINI_API_KEY is required"):
        Settings(_env_file=None)


def test_settings_require_vertex_project_for_vertex_mode() -> None:
    with pytest.raises(ValidationError, match="PA_VERTEX_PROJECT is required"):
        Settings(
            _env_file=None,
            llm_provider=LLMProvider.GEMINI_VERTEX,
            vertex_project=None,
        )
