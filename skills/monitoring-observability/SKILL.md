---
name: monitoring-observability
description: Monitoring and observability with OpenTelemetry, Prometheus, Grafana dashboards, and structured logging
---

# Monitoring & Observability

## The Three Pillars, and Why You Need All of Them

Metrics, logs, and traces answer different questions and make different cost/detail trade-offs — none of them subsumes the others:

- **Metrics** are pre-aggregated numeric time series (counters, histograms, gauges). Cheap to store and query at scale, ideal for dashboards and alerting, but lossy by construction — a request-rate counter can tell you traffic doubled, never *which* request or *which* customer.
- **Logs** are discrete, timestamped, arbitrarily detailed events. They answer "what exactly happened to this one request," but are expensive to store and index at high volume, and slow to query across millions of lines without structure.
- **Traces** capture the causal chain of a single request as it crosses service boundaries — which downstream call was slow, which one failed. Essential once you have more than one service, but full-fidelity tracing at high request volume is expensive, so production tracing is normally sampled (e.g., 1-10% of requests, or 100% of errors).

The connective tissue across all three is a shared identifier — a trace ID propagated through logs and linked to spans — so an alert firing on a metric can jump straight to the logs and trace for the specific requests that tripped it, instead of grepping blind.

## OpenTelemetry Setup

```typescript
import { NodeSDK } from "@opentelemetry/sdk-node";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { OTLPMetricExporter } from "@opentelemetry/exporter-metrics-otlp-http";
import { HttpInstrumentation } from "@opentelemetry/instrumentation-http";
import { PgInstrumentation } from "@opentelemetry/instrumentation-pg";
import { PeriodicExportingMetricReader } from "@opentelemetry/sdk-metrics";

const sdk = new NodeSDK({
  serviceName: "order-service",
  traceExporter: new OTLPTraceExporter({ url: "http://otel-collector:4318/v1/traces" }),
  metricReader: new PeriodicExportingMetricReader({
    exporter: new OTLPMetricExporter({ url: "http://otel-collector:4318/v1/metrics" }),
    exportIntervalMillis: 15000,
  }),
  instrumentations: [new HttpInstrumentation(), new PgInstrumentation()],
});

sdk.start();
process.on("SIGTERM", () => sdk.shutdown());
```

Auto-instrumentation (`HttpInstrumentation`, `PgInstrumentation`) monkey-patches the corresponding modules to emit spans without touching call sites — every inbound HTTP request and outbound Postgres query gets a span for free. `sdk.shutdown()` on `SIGTERM` flushes any buffered spans/metrics before the process exits; skip it and the last export interval's data is silently lost whenever the pod terminates for a deploy or a scale-down.

## Custom Spans and Metrics

```typescript
import { trace, metrics, SpanStatusCode } from "@opentelemetry/api";

const tracer = trace.getTracer("order-service");
const meter = metrics.getMeter("order-service");

const orderCounter = meter.createCounter("orders.created", { description: "Orders created" });
const orderDuration = meter.createHistogram("orders.processing_duration_ms", {
  description: "Order processing duration",
  unit: "ms",
});

async function createOrder(input: CreateOrderInput) {
  return tracer.startActiveSpan("createOrder", async (span) => {
    const start = performance.now();
    try {
      span.setAttributes({ "order.customer_id": input.customerId, "order.item_count": input.items.length });

      const order = await db.order.create({ data: input });

      orderCounter.add(1, { status: "success" });
      span.setStatus({ code: SpanStatusCode.OK });
      return order;
    } catch (error) {
      span.recordException(error as Error);
      span.setStatus({ code: SpanStatusCode.ERROR, message: (error as Error).message });
      orderCounter.add(1, { status: "error" });
      throw error;
    } finally {
      orderDuration.record(performance.now() - start);
      span.end();
    }
  });
}
```

`span.recordException` attaches the stack trace as a span event, separately from `setStatus`, which only marks the span's overall outcome — without it you know the request failed but not why, when looking at the trace alone. Timing the histogram in `finally` (rather than only on the success path) means failed requests contribute to `orders.processing_duration_ms` too — otherwise a failure mode that fails fast would make average latency look artificially good.

## Prometheus Metrics

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: "api-servers"
    static_configs:
      - targets: ["api-1:9090", "api-2:9090"]
    metrics_path: /metrics
  - job_name: "node-exporter"
    static_configs:
      - targets: ["node-exporter:9100"]
```

```typescript
import { collectDefaultMetrics, Histogram, Registry } from "prom-client";

const registry = new Registry();
collectDefaultMetrics({ register: registry });

const httpRequestDuration = new Histogram({
  name: "http_request_duration_seconds",
  help: "HTTP request duration in seconds",
  labelNames: ["method", "route", "status"],
  buckets: [0.01, 0.05, 0.1, 0.5, 1, 2, 5],
  registers: [registry],
});

app.use((req, res, next) => {
  const end = httpRequestDuration.startTimer();
  res.on("finish", () => {
    end({ method: req.method, route: req.route?.path ?? req.path, status: res.statusCode });
  });
  next();
});

app.get("/metrics", async (req, res) => {
  res.set("Content-Type", registry.contentType);
  res.end(await registry.metrics());
});
```

Prometheus **pulls** (scrapes `/metrics` on an interval) rather than receiving pushes — each target must stay reachable and each scrape gets one point-in-time snapshot of the counters/histograms, which is why short-lived jobs need a push gateway instead. `route` is deliberately the route *pattern* (`/orders/:id`), not the raw URL — using the raw path as a label would create one time series per unique order ID, an unbounded-cardinality metric that will eventually blow up Prometheus's memory.

## Structured Logging

```typescript
import pino from "pino";

const logger = pino({
  level: process.env.LOG_LEVEL ?? "info",
  redact: ["req.headers.authorization", "req.headers.cookie", "password", "token"],
});

function requestLogger(req, res, next) {
  const start = Date.now();
  res.on("finish", () => {
    logger.info({
      req: { method: req.method, url: req.url, headers: { authorization: req.headers.authorization } },
      status: res.statusCode,
      duration_ms: Date.now() - start,
      trace_id: req.headers["x-trace-id"],
    }, "request completed");
  });
  next();
}
```

`redact` paths must match the actual shape of the object you log — `"req.headers.authorization"` only does anything if the logged record actually nests a `req.headers` object (as above); redact paths that don't correspond to any field in what you pass to `logger.info()` are silent no-ops, not errors, so it's easy to believe secrets are being scrubbed when they aren't. Always verify a redaction rule by logging a record that contains the sensitive field and checking the output, not just by reading the config.

## Alerting Rules

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          sum by (route) (rate(http_request_duration_seconds_count{status=~"5.."}[5m]))
          /
          sum by (route) (rate(http_request_duration_seconds_count[5m]))
          > 0.05
        for: 5m
        labels: { severity: critical }
        annotations:
          summary: "Error rate above 5% for {{ $labels.route }}"

      - alert: HighLatency
        expr: histogram_quantile(0.99, sum by (le, route) (rate(http_request_duration_seconds_bucket[5m]))) > 2
        for: 10m
        labels: { severity: warning }
        annotations:
          summary: "p99 latency above 2s for {{ $labels.route }}"
```

Both expressions aggregate with `sum by (...)` *before* dividing or computing the quantile, and that's not a style choice — it's required for correctness. Without it, `rate(metric{status=~"5.."}[5m]) / rate(metric[5m])` performs an element-wise vector division that matches series by *identical* label sets on both sides; a numerator series carrying `status="500"` only matches a denominator series that also carries `status="500"`, which is just that same 5xx series again — the ratio comes out as 1 (or the query fails to match at all across instances), never the actual error fraction of total traffic. Aggregating away the labels you don't want in the join (`status` on the numerator, `instance` on both) first, then dividing, is what makes it a true "5xx requests over all requests" ratio. The same reasoning applies to `histogram_quantile`: it needs a vector grouped by only the bucket boundary label `le`; summing `rate(..._bucket[5m])` `by (le, route)` first collapses per-instance/per-pod series into one distribution per route before computing the quantile, instead of computing a separate (and much noisier) quantile per pod.

Correct aggregation isn't sufficient on its own, though — the bucket boundaries themselves have to bracket whatever threshold you alert on. `histogram_quantile` linearly interpolates *within* whichever bucket straddles the target quantile, so with the buckets defined above (`0.01, 0.05, 0.1, 0.5, 1, 2, 5`) a p99 alert firing at `> 2` is comparing against a boundary that actually exists in the data. Had the histogram instead jumped straight from `1` to `5` with nothing in between, a true p99 of 2s and a true p99 of 4s would interpolate to nearly the same estimate, and the `> 2` threshold would be comparing against a number the bucket layout can't actually resolve — always add a bucket boundary near any value you plan to alert on.

## Anti-Patterns

- Logging sensitive data with a redact rule that doesn't match the logged shape, and never verifying it against a real record
- String-interpolated log messages instead of structured fields
- Unbounded label cardinality (raw URLs, user IDs, request IDs as metric labels)
- Dividing or quantile-ing raw per-series rates without aggregating away extraneous labels first
- Histogram buckets with no boundary near the value you alert on (e.g., alerting at `> 2s` with buckets only at `1` and `5`) — `histogram_quantile` interpolates linearly, so the estimate near the threshold is unreliable
- No shared trace ID linking logs, metrics, and traces for the same request
- Alerting on a resource symptom (CPU, memory) without a corresponding user-facing SLO metric
- Building dashboards before SLOs are defined, so nobody agrees on what "normal" looks like

## Checklist

- [ ] OpenTelemetry SDK initialized with auto-instrumentation for HTTP, DB, and messaging, and flushed on `SIGTERM`
- [ ] Custom spans record exceptions, not just a status code, on failure
- [ ] Metric labels use route patterns/enums, never raw high-cardinality values
- [ ] Structured JSON logging with redaction verified against real log shapes
- [ ] Trace context (`trace_id`) propagated across service boundaries and into logs
- [ ] Alert PromQL aggregates away extraneous labels before ratios/quantiles
- [ ] Dashboards show RED metrics (Rate, Errors, Duration) per service
- [ ] Log retention and rotation policies configured
