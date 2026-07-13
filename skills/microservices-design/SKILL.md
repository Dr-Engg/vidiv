---
name: microservices-design
description: Microservices design patterns including service mesh, event-driven architecture, saga pattern, and API gateway
---

# Microservices Design

## Service Boundaries

Draw service boundaries around business capabilities (bounded contexts), not technical layers — a "user service" and an "order service," not a "database service" and a "validation service." Each service owns its data exclusively; nothing outside it touches that data except through the service's own API.

```
order-service/       -> owns orders table, publishes OrderCreated events
inventory-service/   -> owns inventory table, subscribes to OrderCreated
payment-service/     -> owns payments table, handles payment processing
notification-service -> stateless, subscribes to events, sends emails/SMS
```

This decomposition is a direct trade of consistency for independence. A monolith with one database gets strong consistency for free (a single transaction spans orders and inventory) and pays for it with a single deploy unit and a single scaling unit. Splitting into services means `order-service` can deploy, scale, and fail independently of `inventory-service` — smaller blast radius per deploy, no shared-schema migrations blocking every team — but the operation "create an order and reserve inventory" is no longer one transaction. It becomes two services converging via events, with a window where the order exists but inventory hasn't been decremented yet: **eventual consistency**, deliberately accepted in exchange for service autonomy. If your domain can't tolerate that window (e.g., overselling the last unit of a scarce item), that's a signal the two things might need to be one service, or need a synchronous reservation step, not that eventing is wrong in general.

## Event-Driven Communication

```typescript
interface DomainEvent {
  eventId: string;
  eventType: string;
  aggregateId: string;
  timestamp: string;
  version: number;
  payload: Record<string, unknown>;
}

const orderCreatedEvent: DomainEvent = {
  eventId: crypto.randomUUID(),
  eventType: "order.created",
  aggregateId: orderId,
  timestamp: new Date().toISOString(),
  version: 1,
  payload: { customerId, items, totalAmount },
};

await broker.publish("orders", orderCreatedEvent);
```

That `publish` call has its own hazard: if `orderCreatedEvent` is supposed to reflect a row just written to the `orders` table, the database write and the broker publish are two separate operations against two separate systems. A crash or network blip between them either loses the event (order committed, publish never ran) or fabricates one (publish succeeds, then the enclosing DB transaction rolls back). The fix is the **Outbox pattern**: write the business row and an `outbox` row containing the event in the *same* database transaction, then have a separate relay (a polling publisher, or a CDC/log-tailing process like Debezium reading the DB's write-ahead log) publish unsent outbox rows and mark them sent only once the broker acknowledges. That makes "the event eventually gets published" a consequence of the same durability guarantee as the business write, rather than a second independent operation that can fail on its own.

```typescript
async function handleOrderCreated(event: DomainEvent) {
  await db.$transaction(async (tx) => {
    // Insert-or-skip on a unique eventId is the idempotency check —
    // it must happen in the SAME transaction as the side effect below,
    // not as a separate "check, then act, then mark" sequence.
    const { count } = await tx.processedEvent.createMany({
      data: [{ eventId: event.eventId }],
      skipDuplicates: true,
    });
    if (count === 0) return; // already processed this exact delivery — no-op

    const { items } = event.payload as OrderPayload;
    for (const item of items) {
      await tx.inventory.update({
        where: { productId: item.productId },
        data: { quantity: { decrement: item.quantity } },
      });
    }
  });
}
```

Message brokers deliver **at-least-once**: a redelivery after a slow ack, a consumer crash mid-processing, or an at-least-once retry policy will replay the same event. A naive handler that decrements inventory and only *afterward* records `eventId` as processed has a gap — if the process crashes after the decrement but before the mark, or if two consumer instances pick up the same redelivered message concurrently, the decrement runs twice for one logical order. The fix is the **Idempotent Consumer** pattern (also called the Inbox pattern): the "have I seen this eventId" check and the business-effect write happen atomically in one transaction, via a unique constraint on `eventId` that the second delivery collides against and is rejected by, rather than a check-then-act sequence with a race window in between. This is the same class of bug as a rate limiter that records a request before checking whether it was over the limit — the check and the effect must be ordered (and ideally atomic) correctly, not just both present somewhere in the function.

## Saga Pattern (Orchestration)

```typescript
class OrderSaga {
  private steps: SagaStep[] = [
    {
      name: "reserveInventory",
      execute: (ctx) => inventoryService.reserve(ctx.items),
      compensate: (ctx) => inventoryService.release(ctx.items),
    },
    {
      name: "processPayment",
      execute: (ctx) => paymentService.charge(ctx.customerId, ctx.amount),
      compensate: (ctx) => paymentService.refund(ctx.paymentId),
    },
    {
      name: "confirmOrder",
      execute: (ctx) => orderService.confirm(ctx.orderId),
      compensate: (ctx) => orderService.cancel(ctx.orderId),
    },
  ];

  async run(context: SagaContext): Promise<void> {
    const completed: SagaStep[] = [];

    for (const step of this.steps) {
      try {
        Object.assign(context, await step.execute(context));
        completed.push(step);
      } catch (error) {
        for (const s of completed.reverse()) {
          await s.compensate(context); // undo in reverse order of execution
        }
        throw new SagaFailedError(step.name, error);
      }
    }
  }
}
```

The **Saga pattern** replaces a single ACID transaction spanning three services (which would require a distributed transaction coordinator and lock resources across service boundaries — exactly the tight coupling service boundaries are meant to avoid) with a sequence of local transactions, each with a compensating action that semantically undoes it. Compensation runs in reverse order — if `processPayment` fails, only `reserveInventory` has completed and needs undoing, and reversing a longer completed prefix always unwinds the most recently applied effect first, mirroring how you'd manually back out of a partially-completed process. One thing this sketch elides: compensating actions can themselves fail (the refund call times out) and must be retried until they succeed, and — same as the forward steps — need to be idempotent, since a compensation might itself be retried after a partial failure.

## API Gateway Pattern

```yaml
services:
  - name: orders
    url: http://order-service:3000
    routes:
      - paths: ["/api/v1/orders"]
        methods: [GET, POST]
    plugins:
      - name: rate-limiting
        config: { minute: 100 }
      - name: jwt
      - name: correlation-id

  - name: users
    url: http://user-service:3000
    routes:
      - paths: ["/api/v1/users"]
    plugins:
      - name: rate-limiting
        config: { minute: 200 }
```

The gateway is the single entry point that centralizes cross-cutting concerns (auth, rate limiting, request correlation IDs) that every service would otherwise reimplement — and the one place a client-facing API can stay stable while services behind it are split, merged, or renamed. The cost is a new single point of failure and latency hop in every request path, so the gateway itself needs to be highly available and kept thin (routing and policy, no business logic).

## Service Mesh (Sidecar Pattern)

A service mesh moves cross-cutting network concerns — mTLS, retries, timeouts, load balancing, traffic metrics — out of each service's code and into a proxy (Envoy, in Istio/Linkerd's case) deployed as a **sidecar container in the same pod**, intercepting all inbound/outbound traffic transparently:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-service
  labels: { app: order-service }
spec:
  containers:
    - name: order-service
      image: registry.example.com/order-service:1.4.0
      ports: [{ containerPort: 8080 }]
    - name: envoy-sidecar          # injected automatically by the mesh's admission webhook
      image: envoyproxy/envoy:v1.29
      ports: [{ containerPort: 15001 }]
```

```yaml
# Istio DestinationRule: retries + circuit breaking, enforced at the proxy, not in app code
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: inventory-service
spec:
  host: inventory-service
  trafficPolicy:
    connectionPool:
      http: { http1MaxPendingRequests: 50, maxRequestsPerConnection: 10 }
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 30s
      baseEjectionTime: 30s
```

This is the **Sidecar pattern**: it fits here specifically because the concern (network reliability/security policy) is orthogonal to business logic and identical across every service, so pulling it into a co-located proxy means services don't each need a retry/mTLS library in every language they're written in, and policy changes (a new retry budget, a stricter mTLS rule) roll out mesh-wide without touching application code. `outlierDetection` above is the mesh's built-in **Circuit Breaker**: after 5 consecutive 5xx responses it ejects that endpoint from the load-balancing pool for `baseEjectionTime`, rather than continuing to send requests into a downstream instance that's already failing. The trade-off against doing this in-process (see below) is operational: you gain per-service consistency but add a proxy hop to every call and an extra piece of infrastructure (the mesh control plane) to operate.

## Circuit Breaker (In-Process)

When you don't have a mesh, the same idea belongs in the client used to call a downstream service:

```typescript
class CircuitBreaker {
  private state: "closed" | "open" | "half-open" = "closed";
  private failures = 0;
  private openedAt = 0;
  private halfOpenTrialInFlight = false; // gates the probe to a single caller

  constructor(
    private readonly threshold = 5,
    private readonly resetTimeoutMs = 30_000,
  ) {}

  async call<T>(fn: () => Promise<T>): Promise<T> {
    if (this.state === "open") {
      if (Date.now() - this.openedAt < this.resetTimeoutMs) {
        throw new Error("circuit open: downstream call short-circuited");
      }
      if (this.halfOpenTrialInFlight) {
        // Reset window elapsed, but another caller already claimed the
        // trial; without this check every caller racing in at once would
        // each see state "open", each flip it to "half-open", and each
        // send its own request — "one trial" in name only.
        throw new Error("circuit open: half-open trial already in flight");
      }
      this.state = "half-open";
      this.halfOpenTrialInFlight = true;
    } else if (this.state === "half-open") {
      // A trial is already in progress; don't let a second caller sneak
      // through just because the state check above only guards "open".
      throw new Error("circuit open: half-open trial already in flight");
    }

    try {
      const result = await fn();
      this.failures = 0;
      this.state = "closed";
      this.halfOpenTrialInFlight = false;
      return result;
    } catch (error) {
      this.failures += 1;
      this.halfOpenTrialInFlight = false;
      if (this.state === "half-open" || this.failures >= this.threshold) {
        this.state = "open";
        this.openedAt = Date.now();
      }
      throw error;
    }
  }
}
```

Three states, and the transitions are the whole point: **closed** (calls pass through, failures counted), **open** (calls fail immediately without touching the network, once `threshold` consecutive failures accumulate), **half-open** (after `resetTimeoutMs`, exactly one probe request is allowed through to test recovery — success closes the circuit, failure reopens it). That "exactly one" is easy to get wrong: a version that only checks `state === "open"` before flipping to half-open lets every caller racing in after the timeout each flip the state and each send its own probe concurrently, since nothing marks the trial as claimed — the `halfOpenTrialInFlight` flag above is what actually enforces the single-probe guarantee the state-machine description promises. Failing fast while open is what prevents **cascading failure**: without it, every caller of a degraded `inventory-service` keeps sending requests that each wait out a full timeout, piling up threads/connections on the caller side and amplifying one slow dependency into an outage of everything upstream of it. Pair this with a bulkhead (a separate, bounded connection/thread pool per downstream dependency) so a tripped breaker on one dependency can't exhaust resources needed to call a healthy one.

## Health Check / Heartbeat Pattern

```typescript
app.get("/health", async (req, res) => {
  const checks = {
    database: await checkDatabase(),
    cache: await checkRedis(),
    broker: await checkMessageBroker(),
  };

  const healthy = Object.values(checks).every((c) => c.status === "up");

  res.status(healthy ? 200 : 503).json({
    status: healthy ? "healthy" : "degraded",
    checks,
    version: process.env.APP_VERSION,
    uptime: process.uptime(),
  });
});
```

This is the **Health Check (Heartbeat)** pattern: an endpoint that reports not just "the process is running" but "the process and its critical dependencies are usable," consumed by an orchestrator's readiness probe or a load balancer to decide whether to route traffic here at all. It only reports state — it's the orchestrator (or a mesh's outlier detection) that acts on it, by pulling the instance out of rotation.

## Anti-Patterns

- Sharing a database between services — the single fastest way to recreate a monolith's coupling without its transactional guarantees
- Long synchronous HTTP call chains across services — each hop's latency and failure mode compounds, and one slow leaf service stalls everything above it
- A "distributed monolith": services that must deploy together because they share a schema, a library version, or an undocumented ordering assumption
- Marking an event handler idempotent in a comment without an atomic check-then-act guarantee behind it
- Missing circuit breakers/timeouts on inter-service calls, letting one degraded dependency cascade
- Reaching for a distributed transaction/2PC instead of a saga with compensations

## Checklist

- [ ] Each service owns its own data store exclusively
- [ ] Async workflows use events; the resulting eventual-consistency window is an explicit, accepted design choice, not an oversight
- [ ] Event handlers are idempotent via an atomic check-and-record, not a check-then-act sequence
- [ ] Sagas handle multi-service transactions, with compensations that are themselves idempotent and retried
- [ ] Circuit breakers (in-process or via a mesh) protect against cascading failures
- [ ] API gateway centralizes routing, rate limiting, and authentication
- [ ] Health check endpoints report dependency status, consumed by readiness probes
- [ ] Services deploy and scale independently of one another
