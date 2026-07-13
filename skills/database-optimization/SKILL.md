---
name: database-optimization
description: Query optimization, indexing strategies, and database performance tuning for PostgreSQL and MySQL
---

# Database Optimization

## Read the Plan, Don't Guess

`EXPLAIN ANALYZE` actually executes the query and reports real timings and row counts next to the planner's estimates. `EXPLAIN` alone only shows estimates — always prefer `ANALYZE` on anything you're tuning (on a replica or inside a rolled-back transaction if the query writes).

```sql
-- PostgreSQL: BUFFERS shows cache hits/misses, essential for I/O-bound queries
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) SELECT ...;

-- MySQL 8.0.18+
EXPLAIN ANALYZE SELECT ...;
```

Read plans from the innermost (bottom) node outward — that's the first operation the executor actually runs. Signals worth acting on:

- **Seq Scan** feeding a filter on a large table: no usable index, or the planner decided the index wasn't selective enough
- **Nested Loop** where the inner side has a high per-iteration row estimate: the join has no supporting index, cost grows as O(outer_rows × inner_scan_cost)
- **Sort** with no matching index: the ORDER BY column isn't indexed, so Postgres materializes and sorts in work_mem (or spills to disk if it doesn't fit)
- Large gap between estimated and actual rows: statistics are stale — run `ANALYZE table_name`

## Index Strategies and Their Complexity

### B-tree (default)
```sql
CREATE INDEX idx_users_email ON users (email);
CREATE INDEX idx_orders_user_date ON orders (user_id, created_at DESC);
```
A B-tree gives O(log n) point lookups and O(log n + k) range scans (k = rows returned), versus O(n) for a sequential scan. That's why a missing index turns a query from milliseconds to seconds only once the table grows past the point where the full scan no longer fits in cache.

In a composite index, only a **left-anchored prefix** of columns is usable for lookups. Put equality-filtered columns first (they narrow the B-tree traversal the most), then the column used for ORDER BY or range filtering last — that lets Postgres walk the index in already-sorted order instead of adding a separate Sort node.

### Partial Index (PostgreSQL)
```sql
CREATE INDEX idx_orders_pending ON orders (created_at) WHERE status = 'pending';
```
Only rows matching the predicate are indexed, so the index stays small and cheap to maintain even if 99% of the table's rows are `status = 'shipped'`. Use it when a query always filters on the same condition and that condition is selective (a small fraction of the table).

### GIN — Generalized Inverted Index (arrays, JSONB, full-text, mostly-static data)
```sql
CREATE INDEX idx_products_tags ON products USING GIN (tags);
CREATE INDEX idx_docs_search ON documents USING GIN (to_tsvector('english', content));
```
GIN stores one index entry per element (array member, JSONB key, tsvector lexeme) mapping back to a posting list of row pointers — lookups for "does this array contain X" are effectively O(log n) into the entry, then O(k) to walk matches. Writes are comparatively expensive because a single row update can touch many posting lists; Postgres batches this via a pending-list buffer flushed asynchronously.

### GiST (PostgreSQL — spatial, ranges, nearest-neighbor)
```sql
CREATE INDEX idx_locations_point ON locations USING GiST (coordinates);
CREATE INDEX idx_events_period ON events USING GiST (tsrange(start_at, end_at));
```
GiST is a balanced tree of bounding shapes rather than exact keys, so it supports "does this overlap/contain" predicates that a B-tree can't express, at the cost of being lossy (candidate matches are rechecked against the real row). It also supports full-text (`tsvector`) as an alternative to GIN: GiST updates faster and index-builds faster, which matters if the underlying documents change constantly, but its full-text queries run slower than GIN's. Default to GIN for full-text and reach for GiST when write throughput on the indexed column is the bottleneck.

### Covering Index (index-only scans)
```sql
-- PostgreSQL: extra columns stored in the index but not part of the key
CREATE INDEX idx_users_email_name ON users (email) INCLUDE (name);

-- MySQL has no INCLUDE; put the extra columns in the key itself
CREATE INDEX idx_users_email_name ON users (email, name);
```
If every column the query needs is present in the index, Postgres can answer from the index alone (an Index Only Scan) and skip the heap fetch entirely — provided the visibility map shows the pages are all-visible, so this pattern degrades on tables that are updated so heavily VACUUM can't keep the visibility map current.

## N+1 Query Detection

Symptom: one query to fetch parents, then one additional query *per row* to fetch each parent's children — total queries scale as O(N) instead of O(1).

```python
# BAD: N+1 — one query per user
users = db.query(User).all()
for user in users:
    print(user.orders)  # lazy-loads per iteration

# GOOD: single JOIN, ORM hydrates the collection from one result set
users = db.query(User).options(joinedload(User.orders)).all()
```

```javascript
// BAD: N+1
const users = await User.findAll();
for (const user of users) {
  const orders = await Order.findAll({ where: { userId: user.id } });
}

// GOOD: one query with WHERE userId IN (...), ORM groups rows by parent
const users = await User.findAll({ include: [Order] });
```

Detect it by logging query counts per request — a request that fans out to more than ~10 queries for what looks like one logical fetch is almost always this. `joinedload`/`include` collapse it to O(1) queries (or O(log N) if the ORM batches large IN-lists), at the cost of a wider result set from the join duplication (mitigated by using a separate batched query per relation instead of one giant join when the child collection is large).

## Connection Pooling as a Bounded Resource Pool

A database connection is expensive to hold — each one pins a backend process (Postgres) or thread (MySQL) with its own memory, so the pool size is really the answer to "how much backend memory and CPU am I willing to dedicate to connections." This is the same shape as the Bulkhead pattern: cap concurrent consumers of a scarce resource so that a burst of application traffic degrades as queueing latency instead of taking the database down.

```
Starting point: pool_size ≈ (core_count * 2) + effective_spindle_count
Typical web app instance: 10-20 connections, scaled to N instances behind a limit on the DB side
```

PostgreSQL:
- Put PgBouncer (or pgcat) in **transaction mode** in front of Postgres for serverless/high-fan-out clients — it multiplexes many client connections onto a small pool of real backend connections, since each idle client connection still costs the server ~1-10MB and a process slot
- Transaction mode breaks session-level state (prepared statements, `SET` variables, temp tables) since a client's next statement may land on a different backend connection — use session mode if you depend on that
- `idle_in_transaction_session_timeout = '30s'` kills connections that opened a transaction and forgot to commit/rollback, which otherwise hold row locks indefinitely
- Monitor saturation via `pg_stat_activity`

MySQL:
- Size `max_connections` off available RAM (~10MB/connection is a reasonable planning number, more with large sort/join buffers)
- ProxySQL gives the same multiplexing benefit as PgBouncer
- Monitor with `SHOW PROCESSLIST` / `performance_schema`

## Read Replicas: Consistency vs. Throughput

Routing reads to replicas buys you horizontal read scaling, but every replica is asynchronously behind the primary — you're trading strong consistency for availability and throughput (a practical instance of the CAP tradeoff within a single-region deployment). Typical lag is 10-100ms but is unbounded under replica load or network partition, so "read your own write" immediately after a write can silently return stale data if it lands on a replica.

- Route `SELECT` to replicas, all writes to the primary
- Route at the connection level (pick primary vs. replica per transaction), not per statement — mixing binds within one transaction breaks consistency guarantees the transaction is supposed to provide
- For reads that must reflect a write just made by the same request, pin that request to the primary rather than trying to detect "is the replica caught up yet"

```python
# SQLAlchemy: route to primary if this transaction has pending writes
class RoutingSession(Session):
    def get_bind(self, mapper=None, clause=None):
        if self._flushing or self.new or self.dirty or self.deleted:
            return engines["primary"]
        return engines["replica"]
```
(`self.new`/`self.dirty`/`self.deleted` are the sets SQLAlchemy's unit-of-work tracks for pending inserts/updates/deletes — checking them, rather than a nonexistent `is_modified()` call, is what actually tells you a write is in flight.)

## Partitioning: Pruning Trades Write Amplification for Scan Speed

Partitioning splits one logical table into physical children; the planner can prune to only the child partitions a query's WHERE clause can possibly match, turning an O(total_rows) scan into O(rows_in_matching_partitions) — but only when queries actually filter on the partition key. Queries that don't will scan every partition, which is slower than one unpartitioned table due to per-partition planning overhead.

### Range Partitioning (time-series)
```sql
CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY,
    created_at timestamptz NOT NULL,
    data jsonb
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2025_q1 PARTITION OF events
    FOR VALUES FROM ('2025-01-01') TO ('2025-04-01');
CREATE TABLE events_2025_q2 PARTITION OF events
    FOR VALUES FROM ('2025-04-01') TO ('2025-07-01');
```
Dropping `events_2025_q1` to expire old data is an O(1) metadata operation (`DROP TABLE`), versus a `DELETE` that has to visit and dead-tuple every matching row and then wait on autovacuum.

### Hash Partitioning (even write distribution)
```sql
CREATE TABLE sessions (
    id uuid PRIMARY KEY,
    user_id bigint NOT NULL
) PARTITION BY HASH (user_id);

CREATE TABLE sessions_0 PARTITION OF sessions FOR VALUES WITH (MODULUS 4, REMAINDER 0);
CREATE TABLE sessions_1 PARTITION OF sessions FOR VALUES WITH (MODULUS 4, REMAINDER 1);
```
Use this when there's no natural range key and you just want to spread I/O and lock contention across smaller physical objects. Its cost is that a query for one `user_id` still has to consult the hash function rather than an ordered range, so it doesn't help range-scan queries the way RANGE partitioning does.

Consider partitioning once a table passes 50-100GB, or earlier if you need cheap bulk expiry of old data.

## Query Optimization Checklist

1. Run `EXPLAIN ANALYZE`, read it bottom-up
2. Flag sequential scans on tables with >10K rows in the hot path
3. Confirm indexes are actually used (`idx_scan` in `pg_stat_user_indexes`)
4. Watch for implicit casts (`WHERE varchar_col = 123`) that silently defeat an index
5. Replace `SELECT *` with the columns you need — smaller rows, more index-only scan opportunities
6. Add `LIMIT` wherever only a page of results is needed
7. Prefer `EXISTS (...)` over `COUNT(*) > 0` — EXISTS stops at the first match
8. Batch `INSERT`/`UPDATE` in chunks of 500-1000 rows rather than one at a time
9. Avoid wrapping indexed columns in functions in `WHERE` (`WHERE lower(email) = ...` needs a matching expression index)
10. Turn on the slow query log (`log_min_duration_statement = 100`) and act on it

## Dangerous Patterns

- `LIKE '%term%'` on an unindexed column — the leading wildcard prevents B-tree use; use full-text search or `pg_trgm` instead
- `ORDER BY RANDOM()` — sorts the entire table before sampling; use `TABLESAMPLE` or an application-level random offset
- `SELECT DISTINCT` papering over a join that's fanning rows out
- `UPDATE`/`DELETE` without a `WHERE` clause verified via a matching `SELECT` first
- Long-running transactions holding row/table locks and blocking VACUUM
- `OFFSET` for deep pagination — the database still has to scan and discard all skipped rows (O(offset)); use keyset/cursor pagination (`WHERE id > last_seen_id`) for O(log n) instead
