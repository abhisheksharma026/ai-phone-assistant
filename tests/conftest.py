from __future__ import annotations

import os

import pytest

from phone_assistant.config import Settings

# Keep module-level Settings() imports stable during test collection.
os.environ.setdefault("PA_GEMINI_API_KEY", "test-gemini-api-key")
os.environ.setdefault("PA_GDPR_MODE", "false")
os.environ.setdefault("PA_LLM_PROVIDER", "gemini-dev")


@pytest.fixture
def demo_settings() -> Settings:
    return Settings(_env_file=None, gemini_api_key="test-gemini-api-key")
