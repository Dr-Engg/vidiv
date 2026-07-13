---
name: postgres-optimization
description: PostgreSQL optimization including indexes, query plans, partitioning, JSONB operations, and connection pooling
---

# PostgreSQL Optimization

## Index Strategies

```sql
-- B-tree: equality and range, O(log n) lookup / O(log n + k) range scan
CREATE INDEX idx_orders_customer_id ON orders (customer_id);

-- Composite: leftmost columns must be a prefix of the WHERE/ORDER BY to be used.
-- Put equality filters first, the sort/range column last.
CREATE INDEX idx_orders_status_created ON orders (status, created_at DESC);

-- Partial: only indexes rows matching the predicate, so it stays small
-- when the predicate selects a minority of the table
CREATE INDEX idx_orders_pending ON orders (created_at)
  WHERE status = 'pending';

-- Covering: extra columns ride along in the index (INCLUDE), letting an
-- Index Only Scan answer the query without touching the heap
CREATE INDEX idx_users_email_name ON users (email) INCLUDE (name, avatar_url);

-- GIN: inverted index over JSONB keys/array elements — right choice for
-- containment queries (`@>`, `?`) on data that's read far more than written
CREATE INDEX idx_products_metadata ON products USING GIN (metadata);

-- GIN is also the standard choice for full-text search over tsvector
CREATE INDEX idx_articles_search ON articles USING GIN (
  to_tsvector('english', title || ' ' || body)
);

-- Concurrent build: takes longer and requires two table scans, but never
-- holds the ACCESS EXCLUSIVE lock that a plain CREATE INDEX does
CREATE INDEX CONCURRENTLY idx_large_table_col ON large_table (col);
```

GIN vs. GiST for text search: GIN gives faster lookups because it groups all row pointers for a lexeme into one posting list, but every update to an indexed row touches those lists, so write-heavy tables pay for it. GiST is lossy (matches are rechecked against the actual row) and slower to query, but cheaper to update — reach for it only if the indexed documents change constantly and GIN's write cost is the bottleneck. Absent that pressure, GIN is the default.

## Reading Query Plans

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT o.id, o.total, u.name
FROM orders o
JOIN users u ON o.user_id = u.id
WHERE o.status = 'shipped'
  AND o.created_at > NOW() - INTERVAL '30 days'
ORDER BY o.created_at DESC
LIMIT 20;
```

`ANALYZE` actually runs the query, so the plan shows real row counts and timings next to the planner's estimates — run it inside a transaction you roll back if the query mutates data you don't want to touch yet.

What to look for:
- `Seq Scan` on a large table: no usable index, or the predicate isn't selective enough for the planner to prefer one
- `Nested Loop` with a high inner-side row estimate: the join column on one side lacks an index, so cost scales with outer_rows × inner_scan_cost instead of outer_rows × log(inner_rows)
- A `Sort` node with no corresponding `Index Scan`: the ORDER BY isn't satisfied by an index, so Postgres sorts in `work_mem` (or spills to disk — check for `Sort Method: external merge` in the ANALYZE output)
- `Buffers: shared hit` (served from cache) vs. `shared read` (went to disk/OS cache) — a high read ratio on a repeated query usually means `shared_buffers` is undersized for the working set

## Partitioning

```sql
CREATE TABLE events (
    id          BIGINT GENERATED ALWAYS AS IDENTITY,
    event_type  TEXT NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2025_q1 PARTITION OF events
    FOR VALUES FROM ('2025-01-01') TO ('2025-04-01');
CREATE TABLE events_2025_q2 PARTITION OF events
    FOR VALUES FROM ('2025-04-01') TO ('2025-07-01');

-- Index declared on the parent propagates to every partition (PG 11+)
CREATE INDEX ON events (created_at, event_type);
```

The payoff is partition pruning: a query with `WHERE created_at > ...` only plans against the partitions that could match, turning an O(total_rows) scan into O(rows_in_matching_partitions). The cost side: any query that *doesn't* filter on the partition key touches every partition and pays per-partition planning overhead, and a global unique constraint spanning partitions isn't possible (uniqueness can only be enforced per-partition unless the partition key is part of the key). Reach for partitioning once a table passes roughly 10M rows and queries reliably filter on the partition column, or when you need O(1) bulk expiry via `DROP TABLE`/`DETACH PARTITION` instead of a row-by-row `DELETE`.

## JSONB Operations

```sql
-- @> is containment: uses a GIN index, O(log n) into the posting list
SELECT * FROM products
WHERE metadata @> '{"category": "electronics"}'
  AND (metadata ->> 'price')::numeric < 500;

-- jsonb_set replaces one key without rewriting the rest of the document;
-- still requires reading + rewriting the whole row (Postgres has no
-- in-place update — every UPDATE writes a new row version)
UPDATE products
SET metadata = jsonb_set(metadata, '{stock}', to_jsonb(stock_count - 1))
WHERE id = 'abc';

-- Expanding a JSONB array into rows (set-returning function in the FROM
-- clause, not the SELECT list, to avoid surprising row multiplication rules)
SELECT p.id, tag
FROM products p, jsonb_array_elements_text(p.metadata -> 'tags') AS tag
WHERE p.metadata ? 'tags';
```

JSONB is convenient for sparse or schema-varying attributes, but every `(metadata ->> 'price')::numeric` cast on a large table means the planner can't use a plain B-tree on that path unless you build an expression index for it (`CREATE INDEX ... ((metadata ->> 'price')::numeric)`). If a field is queried and typed on every row, it belongs in a real column, not buried in JSONB.

## Connection Pooling

```ini
# pgbouncer.ini
[databases]
app = host=localhost port=5432 dbname=app

[pgbouncer]
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 25
min_pool_size = 5
reserve_pool_size = 5
server_idle_timeout = 300
```

This is the Bulkhead pattern applied to a database: PgBouncer caps how many real backend connections exist (`default_pool_size`) regardless of how many application-side clients (`max_client_conn`) are trying to use the database, so a traffic spike turns into queueing latency in PgBouncer instead of Postgres running out of memory for backend processes. Use **transaction-mode** pooling for typical web request/response workloads — the client only holds a real connection for the duration of one transaction. Use **session-mode** pooling if the application depends on session state (prepared statements, `SET` session variables, temp tables), since transaction mode can hand the next statement to a different backend connection entirely.

## Common Tuning Parameters

```sql
-- Requires pg_stat_statements extension enabled
SELECT query, calls, mean_exec_time, total_exec_time
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;

-- Indexes that have never been used by a scan — candidates to drop
-- (an index still costs write overhead and disk space even if idx_scan = 0)
SELECT indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid))
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;
```

## Anti-Patterns

- Indexing every column speculatively instead of indexing what `pg_stat_statements` shows is actually queried — each extra index adds write cost to every INSERT/UPDATE
- `SELECT *` when only a few columns are needed — defeats index-only scans and moves more bytes than necessary
- Skipping `EXPLAIN ANALYZE` and assuming an index is being used
- Large blobs stored in JSONB instead of a dedicated table/column with a proper type and constraints
- No connection pooler in front of Postgres — each direct connection reserves ~5-10MB of backend memory whether or not it's doing anything
- Running `VACUUM FULL` during peak hours — it takes an `ACCESS EXCLUSIVE` lock and rewrites the entire table; use plain `VACUUM` (non-blocking) or `pg_repack` for online compaction

## Checklist

- [ ] Indexes match actual query patterns (check `pg_stat_statements`)
- [ ] Composite indexes ordered: equality columns first, then the sort/range column
- [ ] `EXPLAIN ANALYZE` run on all critical queries, not just checked once at launch
- [ ] Partial indexes used for frequently-filtered minority subsets
- [ ] Connection pooler (PgBouncer/pgcat) in front of PostgreSQL, sized as a bounded resource pool
- [ ] Table partitioning considered for tables over ~10M rows with a stable filter key
- [ ] Unused indexes identified and dropped
- [ ] `pg_stat_statements` enabled for ongoing query performance monitoring
