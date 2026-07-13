---
name: rust-systems
description: Rust systems programming patterns including ownership, traits, async runtime, error handling, and unsafe guidelines
---

# Rust Systems

## Ownership and Borrowing

```rust
fn process_data(data: &[u8]) -> Vec<u8> {
    data.iter().map(|b| b.wrapping_add(1)).collect()
}

fn modify_in_place(data: &mut Vec<u8>) {
    data.retain(|b| *b != 0);
    data.sort_unstable();
}

fn take_ownership(mut data: Vec<u8>) -> Vec<u8> {
    data.push(0xFF);
    data
}

fn main() {
    let data = vec![1, 2, 3, 0, 4];
    let processed = process_data(&data);   // shared borrow: `data` still usable after
    let mut owned = take_ownership(data);  // move: `data` is no longer usable here
    modify_in_place(&mut owned);           // exclusive borrow, released when the call returns
}
```

Default to borrowing (`&T` for read access, `&mut T` for exclusive read/write
access) and only take ownership when the callee genuinely needs to outlive the
caller's copy or store the value. Every `.clone()` is a deliberate trade of memory
and a copy (`O(n)` for a `Vec`/`String`) for sidestepping the borrow checker — fine
occasionally, a smell if it's how every lifetime conflict gets resolved.

## Error Handling

```rust
use thiserror::Error;

#[derive(Error, Debug)]
pub enum AppError {
    #[error("database error: {0}")]
    Database(#[from] sqlx::Error), // enables `?` to auto-convert sqlx::Error -> AppError

    #[error("not found: {resource} with id {id}")]
    NotFound { resource: &'static str, id: String },

    #[error("validation failed: {0}")]
    Validation(String),
}

type Result<T> = std::result::Result<T, AppError>;

async fn get_user(pool: &PgPool, id: &str) -> Result<User> {
    sqlx::query_as::<_, User>("SELECT * FROM users WHERE id = $1")
        .bind(id)
        .fetch_optional(pool)
        .await?                       // sqlx::Error -> AppError via #[from]
        .ok_or_else(|| AppError::NotFound { resource: "User", id: id.to_string() })
}
```

`thiserror` derives `Display` (and `Error`) from the enum's own shape — no
boilerplate `impl fmt::Display`, no loss of the underlying error via `#[from]` /
`#[source]`. Use it for library-facing errors, where callers need to `match` on
variants. Use `anyhow::Error` at the top of an application (a `main`, a CLI command
handler) where nobody downstream needs to pattern-match — you just want the `?`
operator and a good error chain in the final report.

`.unwrap()` / `.expect()` turn a recoverable `Result`/`Option` into a process abort.
That's a legitimate choice for invariants that really are program bugs if violated
(e.g., a regex literal you wrote failing to compile), but never for anything
touching the network, a database, or user input — those get `?` and a real error
variant instead.

## Traits and Generics

```rust
trait Repository {
    type Item;
    type Error;

    async fn find_by_id(&self, id: &str) -> std::result::Result<Option<Self::Item>, Self::Error>;
    async fn save(&self, item: &Self::Item) -> std::result::Result<(), Self::Error>;
}

struct PgUserRepo {
    pool: PgPool,
}

impl Repository for PgUserRepo {
    type Item = User;
    type Error = AppError;

    async fn find_by_id(&self, id: &str) -> Result<Option<User>> {
        Ok(sqlx::query_as::<_, User>("SELECT * FROM users WHERE id = $1")
            .bind(id)
            .fetch_optional(&self.pool)
            .await?)
    }

    async fn save(&self, user: &User) -> Result<()> {
        sqlx::query("INSERT INTO users (id, name, email) VALUES ($1, $2, $3)")
            .bind(&user.id)
            .bind(&user.name)
            .bind(&user.email)
            .execute(&self.pool)
            .await?;
        Ok(())
    }
}
```

`Repository` is the Repository pattern: callers depend on the trait, not on `sqlx`
or Postgres directly, so a test can swap in an in-memory `HashMap`-backed
implementation. Two caveats specific to native `async fn` in traits (stable since
1.75): the trait as written is **not object-safe** — you cannot make a
`Box<dyn Repository>` from it, because each implementation's returned future is a
distinct, compiler-generated type. If you need dynamic dispatch across
repositories, either box the future explicitly (`fn find_by_id(&self, id: &str) ->
Pin<Box<dyn Future<Output = ...> + Send + '_>>`, which is what the `async-trait`
crate generates for you) or use static dispatch (generics) instead. Second, the
compiler infers `Send`-ness of the generated future per call site; on a
multi-threaded Tokio runtime a future that ends up `!Send` (e.g., because it holds
a `Rc` or a non-`Send` guard across an `.await`) will fail to compile only once you
try to `tokio::spawn` it — worth knowing before you've built five layers on top of
a trait that quietly can't be spawned.

## Async Patterns: Bounded Concurrency

```rust
use std::sync::Arc;
use tokio::sync::Semaphore;
use futures::stream::{self, StreamExt};

async fn fetch_all(urls: Vec<String>, max_concurrent: usize) -> Vec<Result<String>> {
    let semaphore = Arc::new(Semaphore::new(max_concurrent));

    stream::iter(urls)
        .map(|url| {
            let sem = Arc::clone(&semaphore);
            async move {
                let _permit = sem.acquire().await.expect("semaphore never closed here");
                let body = reqwest::get(&url).await.map_err(|e| AppError::Validation(e.to_string()))?
                    .text().await.map_err(|e| AppError::Validation(e.to_string()))?;
                Ok(body)
            }
        })
        .buffer_unordered(max_concurrent) // drives up to `max_concurrent` futures concurrently
        .collect()
        .await
}
```

`buffer_unordered(n)` polls up to `n` of the mapped futures at once and yields each
result as soon as it's ready, not in submission order — that's the right structure
here because we don't care which URL finishes first, only that no more than `n` are
in flight. Complexity: `O(len(urls)/n)` rounds of network latency instead of
`O(len(urls))` if run sequentially, at the cost of `O(n)` concurrent connections
held open at once. The `Semaphore` behind an `Arc` is redundant with `n` given to
`buffer_unordered` in this exact shape — it's shown here because the same pattern
(clone an `Arc<Semaphore>` into each spawned task) is what you need the moment the
concurrent work is `tokio::spawn`ed onto separate tasks rather than driven by one
combinator, where there's no single `buffer_unordered` call left to enforce the cap.

```rust
// `shutdown_timeout` is only on the owned `Runtime`, not on the cloneable `Handle` —
// and it must be called from *outside* the runtime it's shutting down (it blocks the
// calling thread until every task drains or the timeout fires, so calling it from a
// task running on that same runtime would wait on itself).
fn main() {
    let runtime = tokio::runtime::Runtime::new().expect("failed to build runtime");

    runtime.block_on(async {
        tokio::signal::ctrl_c().await.expect("failed to install SIGINT handler");
        // signal in-flight tasks to wind down here (e.g. cancel a token, close a channel)
    });

    runtime.shutdown_timeout(std::time::Duration::from_secs(30));
}
```

## Builder Pattern

```rust
pub struct ServerConfig {
    host: String,
    port: u16,
    workers: usize,
    tls: bool,
}

pub struct ServerConfigBuilder {
    host: String,
    port: u16,
    workers: usize,
    tls: bool,
}

impl Default for ServerConfigBuilder {
    fn default() -> Self {
        Self { host: "0.0.0.0".into(), port: 8080, workers: 4, tls: false }
    }
}

impl ServerConfigBuilder {
    pub fn host(mut self, host: impl Into<String>) -> Self { self.host = host.into(); self }
    pub fn port(mut self, port: u16) -> Self { self.port = port; self }
    pub fn workers(mut self, n: usize) -> Self { self.workers = n; self }
    pub fn tls(mut self, enabled: bool) -> Self { self.tls = enabled; self }

    pub fn build(self) -> ServerConfig {
        ServerConfig { host: self.host, port: self.port, workers: self.workers, tls: self.tls }
    }
}
```

The Builder pattern earns its keep here because `ServerConfig` has several optional
fields with sane defaults — a plain constructor would need every field spelled out
at every call site (or a proliferation of `new_with_tls`, `new_with_workers`
overloads). Each method consumes `self` by value and returns `Self`, so calls chain
(`ServerConfigBuilder::default().port(9090).tls(true).build()`) and the compiler
enforces `build()` is called at most once per builder instance.

## Anti-Patterns

- `.unwrap()` / `.expect()` on paths that can fail from I/O, parsing, or network — reserve them for true invariants.
- Cloning to escape a lifetime conflict instead of restructuring the borrow.
- Holding a `std::sync::MutexGuard` across an `.await` point: the guard isn't `Send`, so it often won't compile under a multi-threaded runtime — and even where it does, the executor can end up parked waiting on a lock that only progresses when the same task is polled again, an effective deadlock. Use `tokio::sync::Mutex` if the lock genuinely must survive an await, or restructure to drop the guard first.
- `Arc<Mutex<Vec<T>>>` as a message queue between tasks — an `mpsc` channel expresses the producer/consumer relationship directly and avoids manual locking.
- `unsafe` blocks without a `// SAFETY:` comment stating the invariant the code relies on.
- Ignoring `#[must_use]` on `Result`-returning functions — the compiler warning is the only thing standing between a swallowed error and a `?`.

## Checklist

- [ ] Errors modeled with `thiserror` (library) or `anyhow` (application), propagated with `?`
- [ ] No `.unwrap()`/`.expect()` on I/O, network, or parse paths
- [ ] Borrowing preferred over cloning; clones are deliberate, not reflexive
- [ ] Concurrent I/O is bounded (`Semaphore`, `buffer_unordered`, or a bounded channel) rather than spawning unboundedly
- [ ] Traits used at consumer boundaries for testability; object-safety needs (boxed futures) considered explicitly if `dyn` dispatch is required
- [ ] Every `unsafe` block has a `// SAFETY:` comment
- [ ] Builder pattern used where a struct has several optional/defaultable fields
- [ ] Clippy run in CI with warnings treated as errors
