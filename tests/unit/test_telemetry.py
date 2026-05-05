from __future__ import annotations

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

from phone_assistant.config import Settings
from phone_assistant.observability.telemetry import (
    create_resource,
    create_tracer_provider,
    setup_telemetry,
)


@pytest.fixture
def demo_settings() -> Settings:
    return Settings(_env_file=None, gemini_api_key="test-gemini-api-key")


def test_create_resource_includes_service_metadata(demo_settings: Settings) -> None:
    resource = create_resource(demo_settings)

    assert resource.attributes["service.name"] == "phone-assistant"
    assert (
        resource.attributes["deployment.environment"] == demo_settings.environment.value
    )
    assert (
        resource.attributes["phone_assistant.llm_provider"]
        == demo_settings.llm_provider.value
    )
    assert (
        resource.attributes["phone_assistant.voice_mode"]
        == demo_settings.voice_mode.value
    )


def test_create_tracer_provider_exports_spans_synchronously(
    demo_settings: Settings,
) -> None:
    exporter = InMemorySpanExporter()
    provider = create_tracer_provider(
        demo_settings,
        span_exporter=exporter,
        span_processor_factory=SimpleSpanProcessor,
    )

    tracer = provider.get_tracer("tests")
    with tracer.start_as_current_span("assistant_turn"):
        pass

    provider.force_flush()
    spans = exporter.get_finished_spans()

    assert len(spans) == 1
    assert spans[0].name == "assistant_turn"
    assert (
        spans[0].resource.attributes["service.name"] == demo_settings.otel_service_name
    )

    provider.shutdown()


def test_setup_telemetry_records_metrics(demo_settings: Settings) -> None:
    metric_reader = InMemoryMetricReader()
    telemetry = setup_telemetry(
        demo_settings,
        span_exporter=InMemorySpanExporter(),
        metric_reader=metric_reader,
        span_processor_factory=SimpleSpanProcessor,
    )

    telemetry.record_turn_latency(1.25, workflow="booking", outcome="success")
    telemetry.record_llm_ttft(0.30, model=demo_settings.llm_router_model)
    telemetry.record_tool_error(tool_name="confirm_booking", error_type="timeout")
    telemetry.update_active_calls(1)
    telemetry.update_active_calls(-1)
    telemetry.force_flush()

    metrics_by_name = _metrics_by_name(metric_reader.get_metrics_data())

    turn_metric = metrics_by_name["pa_turn_latency_seconds"]
    llm_metric = metrics_by_name["pa_llm_ttft_seconds"]
    tool_metric = metrics_by_name["pa_tool_errors_total"]
    active_calls_metric = metrics_by_name["pa_active_calls"]

    assert turn_metric.data.data_points[0].count == 1
    assert turn_metric.data.data_points[0].sum == pytest.approx(1.25)
    assert turn_metric.data.data_points[0].attributes == {
        "workflow": "booking",
        "outcome": "success",
    }

    assert llm_metric.data.data_points[0].count == 1
    assert llm_metric.data.data_points[0].sum == pytest.approx(0.30)
    assert llm_metric.data.data_points[0].attributes == {
        "model": demo_settings.llm_router_model,
    }

    assert tool_metric.data.data_points[0].value == 1
    assert tool_metric.data.data_points[0].attributes == {
        "tool_name": "confirm_booking",
        "error_type": "timeout",
    }

    assert active_calls_metric.data.data_points[0].value == 0
    assert active_calls_metric.data.data_points[0].attributes == {}

    telemetry.shutdown()


def _metrics_by_name(metrics_data: object) -> dict[str, object]:
    metrics_by_name: dict[str, object] = {}
    for resource_metric in metrics_data.resource_metrics:
        for scope_metric in resource_metric.scope_metrics:
            for metric in scope_metric.metrics:
                metrics_by_name[metric.name] = metric
    return metrics_by_name
