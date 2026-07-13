---
name: api-design-patterns
description: REST API design with resource naming, pagination, versioning, and OpenAPI spec generation
---

# API Design Patterns

## Resource Naming

- Plural nouns for collections: `/users`, `/orders`, `/products`.
- Nest to express ownership: `/users/{id}/orders`. Stop at two levels deep — beyond
  that, a query parameter (`/orders?userId=...`) or a top-level resource reads
  clearer than `/users/{id}/orders/{id}/items/{id}`.
- kebab-case in paths: `/user-profiles`, not `/userProfiles` — case sensitivity in
  URLs is a real footgun, kebab-case sidesteps it entirely.
- No verbs in URLs. `POST /users/{id}/activate` encodes an action as a path segment;
  model the action as a resource instead: `POST /users/{id}/activations` creates an
  "activation" record, which also gives you a natural place to look up its history.

## HTTP Methods

| Method | Purpose | Idempotent | Request Body | Success Code |
|--------|---------|------------|---------------|--------------|
| GET | Read resource(s) | Yes | No | 200 |
| POST | Create resource | No | Yes | 201 |
| PUT | Full replace | Yes | Yes | 200 |
| PATCH | Partial update | No | Yes | 200 |
| DELETE | Remove resource | Yes | No | 204 |

"Idempotent" means issuing the same request N times has the same effect as issuing
it once — it's a promise about the *outcome*, not about whether the server does
identical work each time (a repeated `DELETE` of an already-deleted resource still
idempotently results in "gone," even though the second call returns 404 instead of
204). This is why clients and proxies are allowed to safely retry `PUT`/`DELETE`/
`GET` after a dropped connection but not `POST`/`PATCH` — retrying a non-idempotent
request risks a duplicate charge or a duplicate partial update. Return a `Location`
header on `201 Created` pointing at the new resource's URL.

## Status Codes

```
200 OK              successful read/update
201 Created         successful creation
204 No Content      successful delete (no body)
400 Bad Request     malformed request (bad JSON, wrong types) — include field errors
401 Unauthorized    missing or invalid credentials
403 Forbidden       authenticated, but not allowed to do this
404 Not Found       resource does not exist
409 Conflict        state conflict — duplicate key, stale version on optimistic lock
422 Unprocessable   well-formed request, semantically invalid values
429 Too Many Requests   rate limited — include Retry-After
500 Internal Error  unhandled server fault — never leak a stack trace in the body
```

## Error Response Format

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      { "field": "email", "message": "must be a valid email address" },
      { "field": "age", "message": "must be at least 18" }
    ]
  }
}
```

Keep `code` a small, stable, documented vocabulary (`VALIDATION_ERROR`,
`NOT_FOUND`, `RATE_LIMITED`, ...) — clients branch on `code`, not on parsing
`message`, which is meant for humans and free to change wording without breaking
integrations.

## Pagination: Cursor vs. Offset

```
GET /users?limit=20&cursor=eyJpZCI6MTAwfQ

{
  "data": [...],
  "pagination": { "next_cursor": "eyJpZCI6MTIwfQ", "has_more": true }
}
```

A cursor encodes "where the last page ended" (typically the sort key of the last
row, base64'd so it's opaque and clients can't forge or depend on its internal
shape). Each page is then a `WHERE sort_key > :cursor ORDER BY sort_key LIMIT
:limit` query — `O(limit)` rows read regardless of how deep into the collection
the cursor points, and stable under concurrent inserts/deletes (an offset-based
page 5 can silently skip or repeat rows if rows are added/removed ahead of it;
a cursor can't, because it's anchored to a value, not a position).

```
GET /users?page=3&per_page=20

{
  "data": [...],
  "pagination": { "page": 3, "per_page": 20, "total": 245, "total_pages": 13 }
}
```

Offset pagination (`OFFSET n LIMIT m`) costs the database `O(n + m)` work per page
— it still has to scan and discard the first `n` rows — so deep pages against a
large, growing table get progressively slower and can double-count or drop rows
under concurrent writes. It earns its keep only where the dataset is small enough
that cost is negligible, or the product genuinely needs "jump to page 7" and
"total count," which a cursor can't express.

## Filtering and Sorting

```
GET /orders?status=pending&created_after=2025-01-01&sort=-created_at,+total
GET /products?category=electronics&price_min=100&price_max=500
GET /users?search=john&fields=id,name,email
```

`fields` (sparse fieldsets) lets a client opt out of payload it won't use — cheap to
support on the server (project only those columns) and it directly reduces
serialization cost and response size for high-volume list endpoints. Sort direction
as a `-`/`+` prefix keeps multi-key sorting expressible in one query parameter
instead of `sort_by`/`sort_dir` pairs that don't compose past one key.

## Versioning

```
/api/v1/users
/api/v2/users
```

URL path versioning is the simplest to reason about for both server routing and
client debugging (the version is visible in every log line and every curl command),
at the cost of duplicating routes across versions — the alternative, a version
header, keeps URLs stable but hides the version from anything that only logs the
path.

- Never remove or repurpose a field from a published version; only add.
- A new *required* field is a breaking change — it needs a new version, not a patch to the old one.
- Announce deprecation with a `Sunset` header and a real notice period (commonly ~6 months) before turning a version off.
- Support at most two versions concurrently — each additional live version is permanent maintenance burden, not a one-time cost.

## Headers

```
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>
X-Request-Id: <uuid>            # correlates one request across logs/traces
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 47
X-RateLimit-Reset: 1700000000
Retry-After: 30
```

Always echo (or generate, if absent) `X-Request-Id` in the response — it's the
single field that lets a user's bug report be tied back to a specific server-side
log line without guessing by timestamp.

## OpenAPI Spec Guidelines

- Write the spec before the implementation where feasible — a spec reviewed by API
  consumers catches naming/shape mistakes before any code depends on them.
- Use `$ref` for anything reused more than once (`$ref: '#/components/schemas/User'`)
  so the schema has a single source of truth instead of copies drifting apart.
- Attach `examples` to every operation — they double as documentation and as fixtures for contract tests.
- Model polymorphic responses with `oneOf`/`anyOf` plus a discriminator, not a giant optional-everything schema.
- Generate client SDKs from the spec rather than hand-writing them — hand-written clients silently drift from the actual API surface.

```yaml
paths:
  /users/{id}:
    get:
      operationId: getUser
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200':
          description: User found
          content:
            application/json:
              schema: { $ref: '#/components/schemas/User' }
        '404':
          $ref: '#/components/responses/NotFound'
```

## Rate Limiting

Apply limits per user (or API key) and per endpoint — a single global counter lets
one noisy client exhaust capacity meant for everyone else. Prefer a sliding-window
(or sliding-window-counter approximation) over a naive fixed window: a fixed window
lets a client burst up to `2 × limit` requests by concentrating them around the
window boundary (the tail of one window plus the head of the next), which a sliding
window bounds correctly. Whatever the algorithm, check-and-reject must happen
*before* the current request is recorded against the limit — recording it first and
then rejecting still consumes a slot for a request that didn't get served, quietly
shrinking the effective limit under sustained abuse. Always respond `429` with a
`Retry-After` header telling the client exactly when to come back, exempt health
checks and login/token endpoints from the general limit (auth endpoints instead
want their own, stricter limit to slow down credential-stuffing), and log rejected
requests — a spike in 429s is itself a useful abuse signal.
