---
name: tdd-mastery
description: Test-driven development workflow with Red-Green-Refactor cycle across languages
---

# TDD Mastery

## The Cycle

1. **Red** - Write a test for behavior that doesn't exist yet. Watch it fail for the *right* reason (missing implementation, not a typo).
2. **Green** - Write the smallest amount of code that makes it pass. Resist the urge to generalize early.
3. **Refactor** - With the safety net in place, remove duplication and improve names. Tests must stay green throughout.

Never write production code without a failing test that demands it. Keep the loop tight - a few minutes per cycle - so each step is small enough to reason about and cheap to revert.

The discipline matters more than the ritual: the point of writing the test first is that it forces you to design the API from the caller's side before you know how the implementation will work. Code written test-after tends to leak implementation details into its own interface, because the author already knows the internals and stops noticing the awkwardness.

## Arrange-Act-Assert

```
Arrange: build the inputs and collaborators the behavior needs
Act:     invoke exactly one behavior under test
Assert:  check the observable outcome, not incidental side effects
```

One `Act` per test. If you need two acts to get one assertion, the unit under test is probably missing a coarser-grained method. Name tests after the behavior, not the method: `it("rejects a withdrawal that exceeds the balance")`, not `it("test withdraw 2")`.

## Jest / Vitest

```typescript
describe("PricingEngine", () => {
  it("applies a 10% discount once the subtotal passes $100", () => {
    const cart = buildCart([{ price: 40, qty: 3 }]); // subtotal = 120
    const receipt = priceCart(cart, { threshold: 100, rate: 0.1 });
    expect(receipt.total).toBeCloseTo(108); // 120 - 12
  });

  it("rejects pricing an empty cart", () => {
    const cart = buildCart([]);
    expect(() => priceCart(cart, defaultPricing)).toThrow(EmptyCartError);
  });
});
```

Prefer constructor/function injection over `vi.mock()` module interception - it keeps the test's dependency graph visible in the test file instead of hidden in a mock registry. Use `beforeEach` only for setup that every test in the block genuinely needs, and never let one test's mutation leak into the next by sharing an object across `it` blocks.

## pytest

```python
@pytest.fixture
def db_session():
    session = create_test_session()
    yield session
    session.rollback()  # undo writes even if the test raised

def test_register_user_never_stores_the_plaintext_password(db_session):
    user = UserService(db_session).register(email="a@b.com", password="correct horse")
    assert user.password_hash != "correct horse"
    assert verify_password("correct horse", user.password_hash)

@pytest.mark.parametrize("candidate,is_valid", [
    ("", False),          # empty
    ("short1!", False),   # under length minimum
    ("nouppercase1!", False),
    ("ValidPass1!", True),
])
def test_password_policy(candidate, is_valid):
    assert validate_password(candidate) == is_valid
```

Use `pytest.raises(SomeError)` rather than a bare `try/except` in the test body - it fails loudly if no exception is raised at all. Put fixtures shared across multiple test files in `conftest.py`, and mark anything that touches the network or a real database with `@pytest.mark.slow` so `pytest -m "not slow"` gives a fast default loop.

## Go

```go
func TestParseTimeout(t *testing.T) {
    cases := []struct {
        name    string
        input   string
        want    time.Duration
        wantErr bool
    }{
        {"plain seconds", "30s", 30 * time.Second, false},
        {"empty string", "", 0, true},
        {"negative duration rejected", "-5s", 0, true},
    }
    for _, tc := range cases {
        t.Run(tc.name, func(t *testing.T) {
            got, err := ParseTimeout(tc.input)
            if (err != nil) != tc.wantErr {
                t.Fatalf("ParseTimeout(%q) error = %v, wantErr %v", tc.input, err, tc.wantErr)
            }
            if !tc.wantErr && got != tc.want {
                t.Fatalf("ParseTimeout(%q) = %v, want %v", tc.input, got, tc.want)
            }
        })
    }
}
```

Default to table-driven tests for anything with more than two input cases - it turns "add a case" into a one-line diff instead of a copy-pasted function. Extract shared assertions into a helper and call `t.Helper()` inside it so failures report the caller's line number, not the helper's.

## Shaping the Test Pyramid

| Level | Scope | Typical speed | What it can't tell you |
|-------|-------|---------------|-------------------------|
| Unit | One function/class, all collaborators faked | sub-100ms | Whether the real DB schema, network, or third-party API actually behaves this way |
| Integration | A module boundary with a real dependency (DB, queue) | seconds | Whether the full request path through every service works |
| E2E | A full user journey through the deployed stack | tens of seconds+ | Nothing - highest confidence, but slowest and most brittle |

The 70/20/10-ish shape isn't a rule for its own sake, it's a cost tradeoff: unit tests are cheap to write, run, and pin down the exact cause of a failure, so you want as much coverage as possible living there. E2E tests catch the integration failures unit tests are structurally blind to, but they're slow (serialized real I/O), flaky (real timing, real network), and expensive to debug (a failure could be anywhere in the stack) - so you spend that budget only on the handful of flows that actually matter to the business (checkout, login), not on every branch of every function.

## Coverage

- Enforce a line-coverage floor in CI (80% is a common starting point) but track **branch** coverage too - line coverage can hit 100% while an `if` condition's false branch is never executed.
- Exclude generated code, type-only files, and config from the denominator - counting them dilutes the signal for the code that actually has logic.
- Coverage tells you what ran, not what was verified. A test with no assertions can hit every line and prove nothing; write for behavior, and let coverage catch the gaps you missed, not dictate what you test.

```bash
# Jest/Vitest
vitest run --coverage --coverage.thresholds.lines=80 --coverage.thresholds.branches=75

# pytest
pytest --cov=src --cov-branch --cov-fail-under=80

# Go
go test -coverprofile=cover.out -coverpkg=./... ./...
go tool cover -func=cover.out
```

## Mocking

- Mock at the edges of your system - HTTP clients, databases, filesystems, the clock - never the unit you're actually testing.
- Prefer a **fake** (a real, minimal in-memory implementation of the same interface, e.g. an `InMemoryOrderRepository`) over a mock that just records calls. Swapping a real repository for a fake at test time is the Strategy pattern in action: both implement the same interface, and the caller code never knows which one it got.
- Assert on the resulting state or return value, not on "was this method called N times" - the latter locks the test to today's implementation and breaks on any refactor that changes call shape but preserves behavior.
- Reset shared mocks/fakes in `afterEach` / `t.Cleanup` so state from one test can never leak into the next.

## Anti-Patterns

- Asserting on private fields or internal call sequences instead of observable behavior
- A test that stays green after you delete the code it claims to test (no real assertion, or asserting a mock echoed back what you told it to return)
- Two tests that pass only in one execution order because they share mutable module state
- Silencing a flaky test with a retry instead of finding the race or timing bug causing it
- Reaching into private methods directly instead of testing them through the public API that exercises them
- A 40-line `beforeEach` that hides which three lines actually matter for this test
