---
name: redis-patterns
description: Redis patterns including caching strategies, pub/sub, streams for event processing, Lua scripts, and data structures
---

# Redis Patterns

## Cache-Aside (Lazy Loading)

The application, not Redis, owns the read-through/write-through logic: check the cache, fall back to the source of truth on a miss, populate the cache, and explicitly invalidate on writes. This is the Cache-Aside pattern — it's the right default because it only pays the cache-population cost for keys that are actually read, unlike a write-through cache that populates on every write regardless of whether it's ever read again.

```typescript
async function getUser(userId: string): Promise<User | null> {
  const cacheKey = `user:${userId}`;
  const cached = await redis.get(cacheKey);
  if (cached) return JSON.parse(cached);

  const user = await db.user.findUnique({ where: { id: userId } });
  if (user) {
    await redis.set(cacheKey, JSON.stringify(user), "EX", 3600);
  }
  return user;
}

async function invalidateUser(userId: string): Promise<void> {
  await redis.del(`user:${userId}`, `user:${userId}:orders`);
}

// Generic wrapper for the same pattern
async function cacheAside<T>(
  key: string,
  ttlSeconds: number,
  fetcher: () => Promise<T>
): Promise<T> {
  const cached = await redis.get(key);
  if (cached) return JSON.parse(cached);

  const value = await fetcher();
  await redis.set(key, JSON.stringify(value), "EX", ttlSeconds);
  return value;
}
```

The known failure mode is a **cache stampede**: if `user:123` expires while under heavy read load, many concurrent requests all miss at once and all hammer `db.user.findUnique` simultaneously. Mitigate it with either a short-lived per-key lock around the fetch (only one caller repopulates, others wait or serve stale) or by jittering TTLs so keys don't expire in lockstep.

## Rate Limiting with a Sliding Window — and a Real Off-by-One Bug

A sliding-window counter using a sorted set works like this: each request is a member scored by its timestamp; expired members (older than the window) are trimmed on every call, and the remaining cardinality is the request count in the current window. Every operation here is O(log N) (N = members in the set) except the trim, which is O(log N + M) where M is the number of expired members removed — amortized O(log N) since each member is only ever trimmed once.

**The bug this replaces:** a naive implementation trims expired entries, adds the new request's entry, *then* checks whether the count exceeds the limit. Because the add happens before the check, a request that gets rejected has already taken a permanent slot in the window — it counts against every subsequent request until it ages out. Under sustained abuse this makes the effective allowed throughput *lower* than the configured limit, and a client that trips the limit stays effectively throttled well past the window, because its own rejected attempts keep padding the count that blocks it.

The fix is to decide **before** adding: trim and count first, and only write the new member if the request will actually be allowed.

```typescript
// Atomic version: the whole read-decide-write happens as one Lua script,
// so there is no window between "count members" and "add member" where a
// concurrent request from the same client could sneak in and both requests
// see a stale count.
const SLIDING_WINDOW_SCRIPT = `
  local key = KEYS[1]
  local now = tonumber(ARGV[1])
  local window_ms = tonumber(ARGV[2])
  local limit = tonumber(ARGV[3])
  local member = ARGV[4]

  redis.call("ZREMRANGEBYSCORE", key, 0, now - window_ms)
  local count = redis.call("ZCARD", key)

  if count < limit then
    redis.call("ZADD", key, now, member)
    redis.call("PEXPIRE", key, window_ms)
    return 1
  end
  return 0
`;

async function isAllowed(
  clientId: string,
  limit: number,
  windowSeconds: number
): Promise<boolean> {
  const key = `ratelimit:${clientId}`;
  const now = Date.now();
  const member = `${now}:${crypto.randomUUID()}`;

  const allowed = await redis.eval(
    SLIDING_WINDOW_SCRIPT,
    1,
    key,
    now,
    windowSeconds * 1000,
    limit,
    member
  );
  return allowed === 1;
}
```

Why a Lua script and not just a pipeline: a `MULTI`/`EXEC` pipeline is atomic for the commands *inside* it, but "trim, count" and "decide, add" would be two separate round trips here — the decision happens in application code between them, so two concurrent requests for the same client could both read count = limit - 1 and both add, overshooting the limit by the number of racers. The Lua script runs server-side as a single unit, so the count-then-conditionally-add is genuinely atomic.

If you'd rather avoid Lua, a close approximation is to add speculatively and roll back on rejection, using `ZREM` with the *exact* member you just added (never a range removal, or you could delete someone else's entry):

```typescript
async function isAllowedSpeculative(
  clientId: string,
  limit: number,
  windowSeconds: number
): Promise<boolean> {
  const key = `ratelimit:${clientId}`;
  const now = Date.now();
  const windowStart = now - windowSeconds * 1000;
  const member = `${now}:${crypto.randomUUID()}`;

  const pipe = redis.multi();
  pipe.zremrangebyscore(key, 0, windowStart);
  pipe.zadd(key, now, member);
  pipe.zcard(key);
  pipe.expire(key, windowSeconds);
  const results = await pipe.exec();
  const count = results[2][1] as number;

  if (count > limit) {
    await redis.zrem(key, member); // remove exactly the member we added, nothing else
    return false;
  }
  return true;
}
```
This still has a brief race under concurrency (multiple simultaneous requests can transiently push the set slightly over `limit` before each rolls back its own rejected member), but it self-corrects immediately and never leaves a rejected request permanently occupying a slot — which was the actual bug. Prefer the Lua version when correctness under concurrent bursts matters; the speculative version is a reasonable compromise when you want to avoid maintaining a Lua script.

## Pub/Sub

```typescript
const subscriber = redis.duplicate(); // pub/sub puts a connection in a special mode; never share it with command traffic
await subscriber.subscribe("notifications", "orders");

subscriber.on("message", (channel, message) => {
  const event = JSON.parse(message);
  switch (channel) {
    case "notifications":
      handleNotification(event);
      break;
    case "orders":
      handleOrderEvent(event);
      break;
  }
});

async function publishEvent(channel: string, event: object): Promise<void> {
  await redis.publish(channel, JSON.stringify(event));
}
```

Pub/Sub is fire-and-forget: if no subscriber is connected when a message is published, that message is gone — there's no queue, no persistence, no replay. It's the right tool for ephemeral fan-out (live cursor positions, "someone is typing") and the wrong tool for anything that must survive a subscriber being briefly offline.

## Streams for Durable Event Processing

```typescript
async function produceEvent(stream: string, event: Record<string, string>) {
  await redis.xadd(stream, "*", ...Object.entries(event).flat());
}

async function consumeEvents(stream: string, group: string, consumer: string) {
  try {
    await redis.xgroup("CREATE", stream, group, "0", "MKSTREAM");
  } catch {
    // BUSYGROUP: group already exists, fine to ignore
  }

  while (true) {
    const results = await redis.xreadgroup(
      "GROUP", group, consumer,
      "COUNT", 10,
      "BLOCK", 5000,
      "STREAMS", stream, ">"
    );
    if (!results) continue;

    for (const [, messages] of results) {
      for (const [id, fields] of messages) {
        await processMessage(fields);
        await redis.xack(stream, group, id); // only after successful processing
      }
    }
  }
}
```

Unlike Pub/Sub, a Stream persists every entry and a consumer group tracks delivery per-consumer with an explicit ack (`XACK`). A consumer that dies before acking leaves its messages in the Pending Entries List, claimable by another consumer via `XCLAIM`/`XAUTOCLAIM` — that's what buys you at-least-once delivery instead of Pub/Sub's at-most-once. The tradeoff is that you must design `processMessage` to be idempotent, since a crash between processing and acking will redeliver.

## Lua Scripts for Atomic Multi-Step Operations

```typescript
const acquireLock = `
  if redis.call("SET", KEYS[1], ARGV[1], "NX", "EX", ARGV[2]) then
    return 1
  end
  return 0
`;

const releaseLock = `
  if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
  end
  return 0
`;

async function withLock<T>(resource: string, ttlSeconds: number, fn: () => Promise<T>): Promise<T> {
  const token = crypto.randomUUID(); // fencing token: only the holder that set it can release it
  const acquired = await redis.eval(acquireLock, 1, `lock:${resource}`, token, ttlSeconds);
  if (!acquired) throw new Error("Failed to acquire lock");
  try {
    return await fn();
  } finally {
    await redis.eval(releaseLock, 1, `lock:${resource}`, token);
  }
}
```

The release script's compare-then-delete has to happen as one atomic step — if you did `GET` then `DEL` as two separate commands, the lock could expire and be re-acquired by someone else in between, and you'd delete *their* lock. That's exactly what the Lua script prevents by running server-side. Note this is a single-instance lock: it's safe against ordinary contention but not against a Redis primary failover mid-hold (the classic Redlock discussion) — don't use it to protect correctness invariants that a brief double-execution would violate, only to reduce redundant work.

## Anti-Patterns

- Storing large objects (>100KB) uncompressed — Redis is an in-memory store, every byte is RAM you're paying for
- `KEYS *` in production — it's O(N) and single-threaded, blocking every other client; use `SCAN` with a cursor instead
- No TTL on cache entries — memory grows unbounded until eviction policy kicks in and starts dropping unrelated keys
- Using Pub/Sub where durability is required — messages published with no subscriber connected are silently lost
- Treating Redis as the sole copy of important data without a persistence strategy (RDB snapshots, AOF, or treating it as a pure cache with a real source of truth behind it)
- Issuing N sequential round-trip commands where one pipeline would do — each round trip pays full network latency

## Checklist

- [ ] Cache keys follow a consistent naming convention (`entity:id:field`)
- [ ] All cache entries have a TTL to prevent unbounded memory growth
- [ ] `SCAN` used instead of `KEYS` for pattern matching in production
- [ ] Lua scripts used wherever a decision and a write must be atomic together
- [ ] Streams used instead of Pub/Sub when delivery must survive a subscriber outage
- [ ] Connection pooling configured for high-throughput applications
- [ ] Sliding-window rate limiter checks the count **before** adding the new entry (or rolls back its own speculative add) — never counts a rejected request against the limit
- [ ] Distributed locks use a fencing token and TTL, and the release step is a single atomic compare-and-delete
