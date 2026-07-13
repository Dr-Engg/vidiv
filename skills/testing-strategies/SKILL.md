---
name: testing-strategies
description: Testing strategies including contract testing, snapshot testing, mutation testing, property-based testing, and test organization
---

# Testing Strategies

## Organizing by Behavior

```typescript
describe("OrderService.createOrder", () => {
  it("persists a pending order and returns it with a generated ID", async () => {
    const repo = new InMemoryOrderRepository();
    const service = new OrderService(repo);

    const result = await service.createOrder({
      customerId: "c1",
      items: [{ productId: "p1", quantity: 2 }],
    });

    expect(result.id).toBeDefined();
    expect(result.status).toBe("pending");
    expect(await repo.findById(result.id)).toEqual(result);
  });

  it("refuses to create an order with zero items", async () => {
    const service = new OrderService(new InMemoryOrderRepository());

    await expect(
      service.createOrder({ customerId: "c1", items: [] })
    ).rejects.toThrow("Order must have at least one item");
  });
});
```

Group tests by the behavior of the unit (`describe("createOrder")`), not by internal method names that might not survive a refactor. Each test should be runnable in isolation and in any order - if reordering `it` blocks changes the outcome, there's hidden shared state to remove.

## Contract Testing

```typescript
import { PactV4 } from "@pact-foundation/pact";

const provider = new PactV4({ consumer: "OrderService", provider: "UserService" });

describe("UserService contract", () => {
  it("returns a user by id", async () => {
    await provider
      .addInteraction()
      .given("user user-1 exists")
      .uponReceiving("a request for user-1")
      .withRequest("GET", "/api/users/user-1")
      .willRespondWith(200, (builder) => {
        builder.jsonBody({ id: "user-1", name: "Alice", email: "alice@example.com" });
      })
      .executeTest(async (mockServer) => {
        const client = new UserClient(mockServer.url);
        const user = await client.getUser("user-1");
        expect(user.name).toBe("Alice");
      });
  });
});
```

This is consumer-driven contract testing: the consumer (`OrderService`) writes down exactly what it expects from `UserService`, and the resulting contract file is replayed against the real `UserService` in its own CI pipeline. It catches breaking API changes without either service having to run the other one live in tests - a class of bug integration tests miss entirely if the two services are never actually deployed together before release.

## Snapshot Testing

```typescript
import { render } from "@testing-library/react";

it("renders the account summary card", () => {
  const { container } = render(
    <AccountCard account={{ name: "Alice", plan: "pro", seats: 3 }} />
  );
  expect(container).toMatchSnapshot();
});

it("formats an invoice line as expected", () => {
  expect(formatInvoiceLine(mockInvoice)).toMatchInlineSnapshot(`
    "Invoice #INV-104
    Line items: 2
    Due: $210.00"
  `);
});
```

A snapshot only tells you the output *changed*, not whether the new output is *correct* - it has no opinion either way. Treat a snapshot diff in review exactly like a diff to hand-written expected output: read it and decide if the new value is right before accepting it. Blindly running `--ci=false -u` to clear a failing snapshot turns the test into a no-op that always passes. Prefer inline snapshots for anything under ~10 lines so the expectation is visible in the same file as the test.

## Property-Based Testing

```typescript
import fc from "fast-check";

describe("sortUsers", () => {
  it("never changes the number of elements", () => {
    fc.assert(
      fc.property(
        fc.array(fc.record({ name: fc.string(), age: fc.nat(120) })),
        (users) => sortUsers(users, "name").length === users.length
      )
    );
  });

  it("produces a non-decreasing sequence for any input", () => {
    fc.assert(
      fc.property(
        fc.array(fc.record({ name: fc.string(), age: fc.nat(120) })),
        (users) => {
          const sorted = sortUsers(users, "age");
          for (let i = 1; i < sorted.length; i++) {
            if (sorted[i].age < sorted[i - 1].age) return false;
          }
          return true;
        }
      )
    );
  });
});
```

Instead of picking a handful of example inputs by hand, you state an invariant that must hold for *every* input and let the framework generate hundreds of random cases per run, including edge cases (empty array, duplicate keys, extreme numbers) a human wouldn't think to write down. When a generated case fails, fast-check runs a shrinking search to reduce it to the smallest counterexample that still fails - so instead of debugging a random 200-element array, you get something like `[{name: "", age: 0}]`. This is the right tool for pure functions with a clear invariant (sorting, parsing, serialization round-trips); it's a poor fit for stateful or side-effecting code where "for every input" doesn't cleanly apply.

## Integration Tests Against Real Dependencies

```typescript
import { PostgreSqlContainer } from "@testcontainers/postgresql";

let container: Awaited<ReturnType<PostgreSqlContainer["start"]>>;
let db: Database;

beforeAll(async () => {
  container = await new PostgreSqlContainer("postgres:16").start();
  db = await createDatabase(container.getConnectionUri());
  await db.migrate();
}, 60_000);

afterAll(async () => {
  await db.close();
  await container.stop();
});

it("round-trips a user through the real schema", async () => {
  const user = await db.user.create({ name: "Alice", email: "alice@test.com" });
  expect(await db.user.findById(user.id)).toEqual(user);
});
```

Testcontainers boots the actual database engine in Docker rather than an in-memory substitute, so it catches things an in-memory fake structurally cannot: real SQL dialect errors, real constraint violations, real migration ordering bugs. It's slower than a unit test (container startup dominates), which is why it belongs in the integration layer of the pyramid, not sprinkled through every test file.

## Test Doubles - Pick the Right One

"Mock" gets used loosely for all of these, but they behave differently and mixing them up creates false confidence:

- **Stub**: returns canned data, no behavior. `const clock = { now: () => fixedDate }`.
- **Fake**: a real, working implementation with shortcuts (in-memory instead of networked). Behaves correctly, just not production-grade.
- **Spy**: a real or stub implementation that also records what was called, so you can assert on interaction after the fact.
- **Mock**: pre-programmed with expectations about *how* it will be called, and fails the test if those expectations aren't met.

```typescript
function createFakeEmailService(): EmailService {
  const sent: Array<{ to: string; subject: string }> = [];
  return {
    send: async (to, subject) => { sent.push({ to, subject }); },
    getSent: () => sent,
  };
}

const emailService = createFakeEmailService(); // this is a fake, not a "mock"
const service = new NotificationService(emailService);
await service.notifyUser("user-1", "Welcome");

expect(emailService.getSent()).toHaveLength(1);
expect(emailService.getSent()[0].subject).toBe("Welcome");
```

Prefer fakes and stubs over strict mocks for most tests - asserting on the resulting state (`getSent()`) survives refactors that mocks' call-expectation style would break on.

## Anti-Patterns

- Asserting on implementation details (private state, internal call order) instead of observable behavior
- Tests that only pass in one execution order because of shared mutable fixtures
- Reaching for a full mock everywhere integration tests should use a real dependency instead
- Suppressing a flaky test with retries rather than fixing the race condition underneath it
- Exhaustively testing trivial getters while the actual edge cases (empty input, boundary values, concurrent writes) go untested

## Checklist

- [ ] Tests grouped and named by behavior, not by method or file structure
- [ ] Each test is independently runnable and order-independent
- [ ] Contract tests cover every inter-service call your service depends on
- [ ] Snapshot diffs are read and judged in review, never blindly accepted
- [ ] Property-based tests exist for pure functions with a clear invariant (sort, parse, round-trip)
- [ ] Integration tests exercise the real dependency (via testcontainers), not a substitute
- [ ] Test doubles are the right kind for the job - fake/stub by default, mock only when interaction order is the actual thing under test
- [ ] CI flags or quarantines flaky tests instead of letting them erode trust in red builds
