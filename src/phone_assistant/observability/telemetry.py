from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, TypeAlias

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.metrics import Counter, Histogram, Meter, UpDownCounter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanProcessor,
)
from opentelemetry.trace import Tracer

from phone_assistant.config import Settings

INSTRUMENTATION_SCOPE: Final = "phone_assistant"

SpanProcessorFactory: TypeAlias = Callable[[SpanExporter], SpanProcessor]


@dataclass(slots=True)
class Telemetry:
    """Thin telemetry surface for the rest of the application."""

    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    tracer: Tracer
    meter: Meter
    turn_latency_seconds: Histogram
    llm_ttft_seconds: Histogram
    tool_errors_total: Counter
    active_calls: UpDownCounter

    def record_turn_latency(
        self, seconds: float, *, workflow: str, outcome: str
    ) -> None:
        self.turn_latency_seconds.record(
            seconds,
            attributes={"workflow": workflow, "outcome": outcome},
        )

    def record_llm_ttft(self, seconds: float, *, model: str) -> None:
        self.llm_ttft_seconds.record(seconds, attributes={"model": model})

    def record_tool_error(self, *, tool_name: str, error_type: str) -> None:
        self.tool_errors_total.add(
            1,
            attributes={"tool_name": tool_name, "error_type": error_type},
        )

    def update_active_calls(self, delta: int) -> None:
        self.active_calls.add(delta)

    def force_flush(self) -> None:
        self.tracer_provider.force_flush()
        self.meter_provider.force_flush()

    def shutdown(self) -> None:
        _logger = logging.getLogger(__name__)
        for provider in (self.tracer_provider, self.meter_provider):
            try:
                provider.shutdown()
            except Exception:
                _logger.exception("Error shutting down %s", type(provider).__name__)


def create_resource(
    settings: Settings,
    *,
    service_name: str | None = None,
) -> Resource:
    """Build the stable resource labels shared by traces and metrics."""

    resolved_service_name = service_name or settings.otel_service_name

    return Resource.create(
        {
            "service.name": resolved_service_name,
            "deployment.environment": settings.environment.value,
            "phone_assistant.llm_provider": settings.llm_provider.value,
            "phone_assistant.voice_mode": settings.voice_mode.value,
        }
    )


def create_tracer_provider(
    settings: Settings,
    *,
    resource: Resource | None = None,
    service_name: str | None = None,
    span_exporter: SpanExporter | None = None,
    span_processor_factory: SpanProcessorFactory = BatchSpanProcessor,
) -> TracerProvider:
    """Create the SDK tracer provider without mutating global state."""

    exporter = span_exporter or OTLPSpanExporter(
        endpoint=str(settings.otel_endpoint),
        insecure=_is_insecure_endpoint(str(settings.otel_endpoint)),
    )
    provider = TracerProvider(
        resource=resource or create_resource(settings, service_name=service_name),
        sampler=ParentBased(TraceIdRatioBased(settings.otel_trace_sample_ratio)),
    )
    provider.add_span_processor(span_processor_factory(exporter))
    return provider


def create_meter_provider(
    settings: Settings,
    *,
    resource: Resource | None = None,
    service_name: str | None = None,
    metric_reader: MetricReader | None = None,
) -> MeterProvider:
    """Create the SDK meter provider without mutating global state."""

    reader = metric_reader or PeriodicExportingMetricReader(
        OTLPMetricExporter(
            endpoint=str(settings.otel_endpoint),
            insecure=_is_insecure_endpoint(str(settings.otel_endpoint)),
        ),
        export_interval_millis=settings.otel_metrics_export_interval_ms,
    )
    return MeterProvider(
        metric_readers=[reader],
        resource=resource or create_resource(settings, service_name=service_name),
    )


def register_telemetry(
    tracer_provider: TracerProvider,
    meter_provider: MeterProvider,
) -> None:
    """Register telemetry providers globally for application startup."""

    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(meter_provider)


def setup_telemetry(
    settings: Settings,
    *,
    service_name: str | None = None,
    span_exporter: SpanExporter | None = None,
    metric_reader: MetricReader | None = None,
    span_processor_factory: SpanProcessorFactory = BatchSpanProcessor,
    register_global: bool = False,
) -> Telemetry:
    """Create the minimal tracer and metric surface the app will use."""

    resource = create_resource(settings, service_name=service_name)

    tracer_provider = create_tracer_provider(
        settings,
        resource=resource,
        span_exporter=span_exporter,
        span_processor_factory=span_processor_factory,
    )
    meter_provider = create_meter_provider(
        settings,
        resource=resource,
        metric_reader=metric_reader,
    )

    if register_global:
        register_telemetry(tracer_provider, meter_provider)

    meter = meter_provider.get_meter(INSTRUMENTATION_SCOPE)

    return Telemetry(
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        tracer=tracer_provider.get_tracer(INSTRUMENTATION_SCOPE),
        meter=meter,
        turn_latency_seconds=meter.create_histogram(
            "pa_turn_latency_seconds",
            description="End-to-end turn latency.",
            unit="s",
        ),
        llm_ttft_seconds=meter.create_histogram(
            "pa_llm_ttft_seconds",
            description="Time to first token from the LLM provider.",
            unit="s",
        ),
        tool_errors_total=meter.create_counter(
            "pa_tool_errors_total",
            description="Total tool execution errors.",
        ),
        active_calls=meter.create_up_down_counter(
            "pa_active_calls",
            description="Current number of active calls handled by the process.",
        ),
    )


def _is_insecure_endpoint(endpoint: str) -> bool:
    return endpoint.startswith("http://")


__all__ = [
    "Telemetry",
    "create_meter_provider",
    "create_resource",
    "create_tracer_provider",
    "register_telemetry",
    "setup_telemetry",
]
