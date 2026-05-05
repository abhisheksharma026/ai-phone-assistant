from __future__ import annotations
from collections.abc import Mapping, Sequence
import logging
import re
from typing import Any
import structlog
from phone_assistant.config import Settings

_PII_PATTERNS = (
    (re.compile(r"\b\d{2}[./-]\d{2}[./-]\d{2,4}\b"), "<DOB>"),
    (re.compile(r"\b[A-Z]{1,2}\d{8,12}\b"), "<INSURANCE_ID>"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "<EMAIL>"),
    (re.compile(r"\b\+?\d[\d\s().-]{7,}\b"), "<PHONE>"),
)


def configure_logging(settings: Settings) -> None:
    """Configure stdlib logging and structlog once for the process."""

    log_level = getattr(logging, settings.log_level.value)
    logging.basicConfig(level=log_level, format="%(message)s", force=True)

    structlog.configure(
        cache_logger_on_first_use=True,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.processors.add_log_level,
            _scrub_pii,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.EventRenamer("message"),
            structlog.processors.JSONRenderer(),
        ],
    )


def get_logger(name: str | None = None) -> Any:
    """Return a structured logger for application code."""

    return structlog.get_logger(name)


def bind_call_context(call_id: str) -> None:
    """Bind the per-call correlation id to the current async context."""

    structlog.contextvars.bind_contextvars(call_id=call_id)


def clear_call_context() -> None:
    """Clear structured logging context for the current async context."""

    structlog.contextvars.clear_contextvars()


def _scrub_pii(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    for key, value in list(event_dict.items()):
        event_dict[key] = _scrub_value(value)
    return event_dict


def _scrub_value(value: Any) -> Any:
    if isinstance(value, str):
        return _scrub_text(value)
    if isinstance(value, Mapping):
        return {key: _scrub_value(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        return [_scrub_value(item) for item in value]
    return value


def _scrub_text(value: str) -> str:
    for pattern, replacement in _PII_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


__all__ = [
    "bind_call_context",
    "clear_call_context",
    "configure_logging",
    "get_logger",
]
