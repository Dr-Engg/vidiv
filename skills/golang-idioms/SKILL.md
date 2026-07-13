---
name: golang-idioms
description: Idiomatic Go patterns for error handling, interfaces, concurrency, testing, and module management
---

# Go Idioms

## Error Handling

Errors are values, not control flow. Library code returns them; it never panics for
expected failure modes.

```go
func LoadConfig(path string) (Config, error) {
    data, err := os.ReadFile(path)
    if err != nil {
        return Config{}, fmt.Errorf("read config %s: %w", path, err)
    }

    var cfg Config
    if err := json.Unmarshal(data, &cfg); err != nil {
        return Config{}, fmt.Errorf("parse config: %w", err)
    }
    return cfg, nil
}
```

`%w` wraps the original error so callers can walk the chain with `errors.Is` /
`errors.As` instead of doing brittle string matching. Wrap at every layer that adds
useful context; don't wrap and log at the same layer — that duplicates the same
failure in your logs once per stack frame it passes through.

Sentinel errors and typed errors solve different problems:

```go
var ErrNotFound = errors.New("not found") // identity check: errors.Is(err, ErrNotFound)

type ValidationError struct { // carries data: errors.As(err, &ve) to extract Field
    Field  string
    Reason string
}

func (e *ValidationError) Error() string {
    return fmt.Sprintf("field %s: %s", e.Field, e.Reason)
}

func GetUser(id string) (User, error) {
    u, ok := store[id]
    if !ok {
        return User{}, fmt.Errorf("user %s: %w", id, ErrNotFound)
    }
    return u, nil
}

user, err := GetUser(id)
switch {
case errors.Is(err, ErrNotFound):
    http.Error(w, "user not found", http.StatusNotFound)
    return
case err != nil:
    http.Error(w, "internal error", http.StatusInternalServerError)
    return
}
```

Use a sentinel when callers only need to check *which* error occurred. Use a typed
error (checked with `errors.As`) when callers need data out of it. Never compare
`err.Error()` strings — that breaks the moment the message text changes.

## Interface Design

```go
type UserStore interface {
    GetUser(ctx context.Context, id string) (User, error)
    CreateUser(ctx context.Context, u User) error
}

func NewService(store UserStore, logger *slog.Logger) *Service {
    return &Service{store: store, logger: logger}
}
```

This is constructor-based dependency injection: `Service` depends on the `UserStore`
abstraction, not a concrete Postgres or in-memory implementation, so tests can pass a
fake without a database. The Go-specific twist versus DI in other languages: define
the interface next to the *consumer* (`Service`), not next to the implementation.
That way the interface only ever has the methods the consumer actually calls, which
keeps it small and lets any type — including ones from packages that never heard of
your `Service` — satisfy it structurally. A single-method interface is idiomatically
named `<Verb>er`: `Reader`, `Closer`, `Stringer`.

## Concurrency: Bounded Worker Pool

A channel is a thread-safe FIFO queue with built-in blocking semantics, which makes
it the right structure for a producer/consumer handoff — no separate lock or condvar
needed to coordinate "wait until there's work" or "wait until there's room."

```go
func Process(ctx context.Context, jobs <-chan Job, workers int) <-chan Result {
    results := make(chan Result, workers) // buffered: decouples worker cadence from consumer cadence
    var wg sync.WaitGroup

    for range workers {
        wg.Add(1)
        go func() {
            defer wg.Done()
            for job := range jobs {
                if ctx.Err() != nil { // don't start new work once cancelled
                    return
                }
                res := job.Execute()
                select {
                case results <- res:
                case <-ctx.Done():
                    return
                }
            }
        }()
    }

    go func() {
        wg.Wait()
        close(results) // signals "no more values" to range loops downstream
    }()
    return results
}
```

With `W` workers and `N` jobs of roughly uniform cost `c`, wall-clock time is
`O(N/W · c)` until you saturate some external resource (DB connections, CPU cores,
downstream API rate limits) — beyond that point adding workers increases contention
without increasing throughput. The buffered `results` channel of size `W` is the
backpressure valve: if the consumer falls behind, workers block on the send instead
of piling up unbounded results in memory, trading a little latency for a hard cap on
memory (`O(W)` extra buffered results, not `O(N)`).

### Bounded Fan-Out (semaphore / bulkhead)

When you need to run a fixed function over a slice of `N` independent items but must
cap how many run concurrently (e.g., not overwhelming a downstream API), a counting
semaphore implemented as a buffered channel does the job:

```go
func FanOut[T, R any](items []T, fn func(T) R, concurrency int) []R {
    sem := make(chan struct{}, concurrency)
    results := make([]R, len(items))
    var wg sync.WaitGroup

    for i, item := range items {
        wg.Add(1)
        sem <- struct{}{} // blocks here once `concurrency` goroutines are in flight
        go func() {
            defer func() { <-sem; wg.Done() }()
            results[i] = fn(item)
        }()
    }
    wg.Wait()
    return results
}
```

Time is `O(N/concurrency · cost(fn))`, space is `O(N)` for the results slice plus
`O(concurrency)` live goroutine stacks — deliberately not `O(N)` goroutines at once,
which is what makes this a bulkhead: one slow or huge batch can't starve the rest of
the process of memory or scheduler time. Since Go 1.22, `item` and `i` are
per-iteration loop variables, so closing over them directly in the goroutine is safe
without the old `item := item` shadow trick.

Rules:
- Every function that can block must take `context.Context` as its first parameter.
- Every goroutine must have an explicit stop condition — cancellation, channel
  close, or `WaitGroup` — decided *before* you spawn it, not after you notice a leak.
- Reach for a buffered channel when you need backpressure; reach for `sync.Mutex`
  when you're protecting a small shared value, not routing work between goroutines.

## Context Propagation

```go
func (s *Service) HandleRequest(ctx context.Context, req Request) (Response, error) {
    ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
    defer cancel() // always pair WithTimeout/WithDeadline with cancel to free timer resources

    user, err := s.store.GetUser(ctx, req.UserID)
    if err != nil {
        return Response{}, fmt.Errorf("get user: %w", err)
    }
    return s.processRequest(ctx, req)
}
```

`context.Context` carries two things down a call graph: a cancellation/deadline
signal, and a small bag of request-scoped values (trace ID, auth principal). Use
`WithValue` only for the latter — data that's genuinely per-request and orthogonal
to the function signature, never for things like a DB handle or logger that should
just be an explicit parameter or struct field. Never store a `Context` in a struct;
it has a lifetime tied to one request/operation, and stashing it decouples that
lifetime from the struct's, inviting stale-cancellation bugs.

## Table-Driven Tests

```go
func TestValidateEmail(t *testing.T) {
    tests := []struct {
        name  string
        email string
        want  bool
    }{
        {"valid", "user@example.com", true},
        {"missing @", "userexample.com", false},
        {"empty", "", false},
        {"double @", "user@@example.com", false},
        {"subdomain", "user@mail.example.com", true},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            if got := ValidateEmail(tt.email); got != tt.want {
                t.Errorf("ValidateEmail(%q) = %v, want %v", tt.email, got, tt.want)
            }
        })
    }
}

func newTestServer(t *testing.T) *httptest.Server {
    t.Helper()
    srv := httptest.NewServer(setupRoutes())
    t.Cleanup(srv.Close) // runs even if the test fails, unlike a defer in a helper called by many tests
    return srv
}
```

`t.Helper()` makes failures report the caller's line, not the helper's. Prefer
`t.Cleanup` over `defer` in shared setup functions — cleanups stack and run in LIFO
order regardless of which helper registered them, which composes better than
threading `defer` through multiple layers of test helpers.

## Module Management

```bash
go mod tidy          # add missing requires, drop unused ones
go mod verify        # check downloaded modules against go.sum checksums
go list -m -u all    # show available updates
go get -u ./...      # apply updates
```

Run `go mod tidy` before every commit that touches imports — a stale `go.mod` is a
common source of "works on my machine." Review changelogs before bumping major
versions; Go's module system enforces semantic import versioning, so a `v2+` module
literally has a different import path, which is a deliberate signal to stop and read
what changed.

## Zero-Value Design

Design types so the zero value is already usable — it removes a whole class of
"must call `New()` first" bugs.

```go
var mu sync.Mutex     // zero value: unlocked, ready to use
var buf bytes.Buffer  // zero value: empty buffer, ready to use

type Server struct {
    Addr    string        // "" is a legitimate placeholder, not garbage
    Handler http.Handler  // nil handled explicitly below
    Timeout time.Duration // 0 reads naturally as "no timeout"
}

func (s *Server) ListenAndServe() error {
    addr := s.Addr
    if addr == "" {
        addr = ":8080"
    }
    handler := s.Handler
    if handler == nil {
        handler = http.DefaultServeMux
    }
    return http.ListenAndServe(addr, handler)
}
```

Use pointer receivers when a method mutates the receiver or the type is large/copying
it would be wasteful; use value receivers for small read-only types. Keep receiver
kind consistent across a type's method set — mixing pointer and value receivers on
the same type is a common source of subtle aliasing bugs.

## Structured Logging

```go
logger := slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
    Level: slog.LevelInfo,
}))

logger.Info("request handled",
    slog.String("method", r.Method),
    slog.String("path", r.URL.Path),
    slog.Int("status", status),
    slog.Duration("latency", time.Since(start)),
)
```

`log/slog` (standard library since Go 1.21) gives you structured key/value fields
instead of interpolated strings, so logs are directly queryable in whatever backend
ingests them. Always include a request ID and operation name — that's the join key
you'll need when correlating a log line back to a trace.

## Common Anti-Patterns

- Returning `any` where a concrete type or a small interface would do.
- Complex logic in `init()` — it runs at import time and can't be mocked or skipped in tests.
- Discarding errors with `_` and no comment explaining why it's safe to ignore.
- Spawning a goroutine with no path to stop it (no context, no channel close, no `WaitGroup`).
- Locking a `sync.Mutex` around more code than the shared state actually needs — widens contention for no benefit.
- Reaching for channels to protect a single shared counter or map when a `sync.Mutex` (or `sync/atomic`) is simpler and just as correct.
