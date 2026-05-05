from __future__ import annotations

import json
import logging

import pytest

from phone_assistant.config import Settings
from phone_assistant.observability import (
    bind_call_context,
    clear_call_context,
    configure_logging,
    get_logger,
)


@pytest.fixture
def demo_settings() -> Settings:
    return Settings(_env_file=None, gemini_api_key="test-gemini-api-key")


@pytest.fixture
def configured_logging(demo_settings: Settings) -> None:
    clear_call_context()
    configure_logging(demo_settings)
    yield
    clear_call_context()


def test_logging_emits_json_with_call_context(
    configured_logging: None, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="voice")
    bind_call_context("call-123")

    get_logger("voice").info("call_started", stage="router")

    log_event = _read_log_event(caplog)
    assert log_event["call_id"] == "call-123"
    assert log_event["logger"] == "voice"
    assert log_event["level"] == "info"
    assert log_event["message"] == "call_started"
    assert log_event["stage"] == "router"


def test_logging_scrubs_known_pii(
    configured_logging: None, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="voice")
    get_logger("voice").info(
        "pii_detected",
        email="alice@example.com",
        note="Call +49 30 12345678 on 12/03/1988 with AB12345678",
        nested={"contact": "alice@example.com", "history": ["AB12345678"]},
    )

    log_event = _read_log_event(caplog)
    assert log_event["email"] == "<EMAIL>"
    assert "<PHONE>" in log_event["note"]
    assert "<DOB>" in log_event["note"]
    assert "<INSURANCE_ID>" in log_event["note"]
    assert "alice@example.com" not in log_event["note"]
    assert log_event["nested"]["contact"] == "<EMAIL>"
    assert log_event["nested"]["history"] == ["<INSURANCE_ID>"]


def _read_log_event(caplog: pytest.LogCaptureFixture) -> dict[str, object]:
    assert caplog.records
    return json.loads(caplog.records[-1].message)
