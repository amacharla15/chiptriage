import { context, propagation, type Span, SpanStatusCode, trace } from "@opentelemetry/api";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { NodeSDK } from "@opentelemetry/sdk-node";
import type { FastifyInstance, FastifyRequest } from "fastify";

const tracer = trace.getTracer("chiptriage");
const spans = new WeakMap<FastifyRequest, Span>();

// returns a function that sends the last spans and stops
export function startTracing(): () => Promise<void> {
  if (!process.env.OTEL_EXPORTER_OTLP_ENDPOINT) return async () => {};
  const sdk = new NodeSDK({ serviceName: "api", traceExporter: new OTLPTraceExporter(), instrumentations: [] });
  sdk.start();
  return () => sdk.shutdown();
}

// puts the trace id in the job, so the worker's spans join this trace
export function addTrace<T extends object>(job: T) {
  const carrier = {};
  propagation.inject(context.active(), carrier);
  return { ...job, ...carrier };
}

export function traceRequests(app: FastifyInstance) {
  app.addHook("onRequest", (request, reply, done) => {
    const route = request.routeOptions.url ?? "unknown";
    // reads happen all the time, so only trace what changes something
    if (request.method === "GET") return done();
    const span = tracer.startSpan(request.method + " " + route);
    spans.set(request, span);
    context.with(trace.setSpan(context.active(), span), done);
  });
  app.addHook("onResponse", async (request, reply) => {
    const span = spans.get(request);
    if (!span) return;
    span.setAttribute("http.response.status_code", reply.statusCode);
    if (reply.statusCode >= 500) span.setStatus({ code: SpanStatusCode.ERROR });
    span.end();
  });
}
