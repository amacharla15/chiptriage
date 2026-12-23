# OpenTelemetry traces. The trace id travels inside the job, so one run is one trace.
import os

from opentelemetry import propagate, trace

tracer = trace.get_tracer("chiptriage")


def start_tracing():
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    provider = TracerProvider(resource=Resource.create({"service.name": "worker"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)


def stop_tracing():
    provider = trace.get_tracer_provider()
    if hasattr(provider, "shutdown"):
        provider.shutdown()   # sends what is still waiting


def add_trace(job):
    propagate.inject(job)
    return job


def job_span(job):
    name = job.get("kind", "test") + " job"
    details = {k: v for k, v in job.items() if k in ("run_id", "test_id", "report_id")}
    return tracer.start_as_current_span(name, context=propagate.extract(job), attributes=details)
