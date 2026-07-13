---
name: security-hardening
description: Application security covering input validation, auth, headers, secrets management, and dependency auditing
---

# Security Hardening

## Input Validation

Validate everything at the trust boundary (the first line of server code that touches the request). Client-side validation is a UX nicety, not a control - it runs in an environment the attacker fully controls.

```typescript
import { z } from "zod";

const CreateUserSchema = z.object({
  email: z.string().email().max(255),
  name: z.string().min(1).max(100).regex(/^[\p{L}\s'-]+$/u),
  age: z.number().int().min(13).max(150),
});

function createUser(req: Request) {
  const result = CreateUserSchema.safeParse(req.body);
  if (!result.success) {
    return { status: 400, errors: result.error.flatten().fieldErrors };
  }
  // result.data is now typed and known-valid
}
```

- Prefer an **allowlist** (define exactly what's acceptable, reject everything else) over a denylist (enumerate known-bad patterns and hope you thought of all of them). This is a fail-safe-default: an allowlist fails closed on anything unexpected, including attack patterns nobody has invented yet; a denylist fails open on anything the list's author didn't anticipate.
- Validate type, length, format, and range on every field - a schema that only checks type still lets through a 10MB "name".
- For file uploads, check the declared MIME type, the extension, *and* the magic bytes of the actual content - each alone is trivially spoofed by renaming a file or setting an arbitrary `Content-Type` header.
- Cap request body size at the proxy/server level (e.g. 1MB) before it ever reaches application code, so a validation-heavy handler can't be used as a memory-exhaustion vector.

## Output Encoding

```typescript
// HTML context: rely on the framework's auto-escaping (React escapes {expr} by
// default). Never feed user input to dangerouslySetInnerHTML/innerHTML/v-html.

// URL context: encode each parameter individually, not the whole query string
const safeUrl = `/search?q=${encodeURIComponent(userInput)}`;

// JSON context: JSON.stringify already escapes quotes/control characters
const safeJson = JSON.stringify({ query: userInput });
```

The rule is context-specific escaping: what's safe to emit into an HTML attribute is not the same escaping as what's safe inside a `<script>` block or a URL query param. Never hand-build HTML by string concatenation with user input - that's the class of bug templating auto-escaping exists to eliminate entirely.

## SQL Injection

```python
# NEVER - user_id is spliced directly into the query text
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")

# Parameterized: the driver sends the value separately from the query plan
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
```

```typescript
// NEVER
db.query(`SELECT * FROM users WHERE email = '${email}'`);

// Parameterized
db.query("SELECT * FROM users WHERE email = $1", [email]);
```

Parameterization works because the value is never parsed as SQL syntax - the placeholder is bound after the query is already compiled, so there's no string for `'; DROP TABLE users; --` to break out of. String interpolation and an ORM's raw-SQL escape hatch both reintroduce the exact same hole; if you must write raw SQL, parameterize it the same way.

## CSRF Protection

```typescript
import { randomBytes, timingSafeEqual } from "crypto";

function generateCsrfToken(): string {
  return randomBytes(32).toString("hex");
}

// Constant-time compare that never throws on mismatched input. A naive
// `timingSafeEqual(a, b)` call throws when the two buffers differ in length,
// so an attacker's request would crash the middleware instead of being
// rejected with 403 - and Node's function only accepts Buffers, not strings.
function tokensMatch(submitted: string | undefined, expected: string | undefined): boolean {
  if (!submitted || !expected) return false;
  const a = Buffer.from(submitted);
  const b = Buffer.from(expected);
  if (a.length !== b.length) return false; // safe: token length isn't a secret
  return timingSafeEqual(a, b);
}

function csrfMiddleware(req, res, next) {
  if (["POST", "PUT", "PATCH", "DELETE"].includes(req.method)) {
    const token = req.headers["x-csrf-token"] || req.body?._csrf;
    if (!tokensMatch(token, req.session.csrfToken)) {
      return res.status(403).json({ error: "Invalid CSRF token" });
    }
  }
  next();
}
```

The length check before `timingSafeEqual` doesn't reopen a timing side channel here, because the CSRF token's length is fixed and public (32 random bytes, hex-encoded) - it's not the secret being protected, its *value* is. What must stay constant-time is the byte-by-byte comparison of two equal-length buffers, which is exactly what `timingSafeEqual` does once the lengths already match.

For pure token-based APIs (`Authorization: Bearer ...`, no cookies), CSRF doesn't apply - the attack relies on the browser auto-attaching an ambient credential (a cookie), which never happens for a header the attacker's page cannot set on a cross-origin request.

## Content Security Policy

```
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-{random-per-response}';
  style-src 'self' 'unsafe-inline';
  img-src 'self' data: https:;
  font-src 'self';
  connect-src 'self' https://api.example.com;
  frame-ancestors 'none';
  base-uri 'self';
  form-action 'self';
```

Start from `default-src 'self'` and add specific sources as things break, rather than starting permissive and trying to lock down later. Use a per-response `nonce` for inline `<script>` tags instead of `'unsafe-inline'` - a stolen/guessed nonce is useless on the next response since it's regenerated every time. Roll out a new policy with `Content-Security-Policy-Report-Only` and a `report-uri`/`report-to` endpoint first, so you find out what it would have broken before it actually blocks anything.

## Security Headers

```
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Set these on every response, not just HTML pages - an API response missing `X-Content-Type-Options` can still be abused if a browser is tricked into rendering it. Use `helmet` (Node) or your framework's equivalent so the defaults stay current as new headers get standardized.

## Rate Limiting

```typescript
const rateLimits = {
  "POST /auth/login":    { windowMs: 15 * 60_000, max: 5 },
  "POST /auth/register": { windowMs: 60 * 60_000, max: 3 },
  "POST /api/*":         { windowMs: 60_000, max: 60 },
  "GET /api/*":          { windowMs: 60_000, max: 120 },
};

// Sliding-window log, backed by a Redis sorted set keyed per user+endpoint.
// Each member is scored by its own timestamp so we can drop everything
// outside the window in one call.
//
// The evict/count/add sequence runs as a single Lua script via EVAL, which
// Redis executes atomically - no other command from any client interleaves
// partway through. That atomicity is what actually closes the race: if this
// were four separate round trips (ZREMRANGEBYSCORE, ZCARD, ZADD, PEXPIRE),
// two concurrent requests could both run ZCARD and see count = limit - 1
// before either has added its entry, and both would be admitted. Ordering
// "count before add" only prevents the off-by-one; only atomicity prevents
// the concurrent double-admit, and login/credential-stuffing traffic is
// exactly the concurrent, bursty case where that race gets exercised.
const RATE_LIMIT_SCRIPT = `
  local key, now, windowMs, limit = KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
  redis.call("ZREMRANGEBYSCORE", key, 0, now - windowMs)
  if tonumber(redis.call("ZCARD", key)) >= limit then
    return 0 -- reject BEFORE recording - a rejected request must not consume a slot
  end
  redis.call("ZADD", key, now, now .. ":" .. ARGV[4])
  redis.call("PEXPIRE", key, windowMs)
  return 1
`;

async function checkRateLimit(
  redis: Redis, key: string, limit: number, windowMs: number
): Promise<boolean> {
  const now = Date.now();
  // eval() ships the whole script + KEYS/ARGV in one round trip; "1" is the
  // numkeys count ioredis needs to split KEYS from ARGV.
  const allowed = await redis.eval(
    RATE_LIMIT_SCRIPT, 1, key, now, windowMs, limit, crypto.randomUUID()
  );
  return allowed === 1;
}
```

Checking `count > limit` instead of `count >= limit`, or adding the entry before checking, would silently let one extra request per window through even with atomicity in place - so the ordering inside the script still matters. But the ordering alone, run as separate commands, was never sufficient: only wrapping the sequence in a single `EVAL` removes the window where two concurrent requests can both observe the same pre-add count. Return `429` with a `Retry-After` header, and apply the tightest limits to authentication endpoints since they're the ones brute-force and credential-stuffing attacks target.

## JWT Handling

- Keep access tokens short-lived (around 15 minutes); pair with a longer-lived refresh token (7-30 days) stored in an `httpOnly`, `Secure`, `SameSite` cookie so JavaScript can never read it.
- Sign with RS256 (asymmetric) when multiple services need to verify tokens but only one issues them - verifiers only need the public key, so a compromised verifier can't forge tokens. HS256 (symmetric) is fine for a single monolith that both signs and verifies with the same secret.
- Never put sensitive data in the payload - a JWT is base64url-encoded and readable by anyone who has the token, not encrypted.
- Validate `iss`, `aud`, `exp`, and `nbf` on every verification, not just at login - a token issued for a different audience or already expired must be rejected on every request, not trusted because it once passed a check.
- Support revocation despite JWTs being stateless by design: either keep a denylist of revoked token IDs (checked on each request) or a per-user token version/generation counter that gets bumped on logout/password change, invalidating every token issued before the bump.

```typescript
const payload = jwt.verify(token, publicKey, {
  algorithms: ["RS256"], // pin the algorithm - never let the token specify it (alg-confusion attack)
  issuer: "auth.example.com",
  audience: "api.example.com",
  clockTolerance: 30,
});
```

## Secrets Management

- Never commit secrets - `.env` files belong in `.gitignore`, not in the repo with a promise to remember to remove them later.
- Use a real secrets manager in production (AWS Secrets Manager, HashiCorp Vault, Doppler) rather than plain environment variables baked into a container image or CI config.
- Rotate regularly (90 days is a reasonable ceiling for API keys) and use distinct secrets per environment, so a leaked staging key can't be replayed against production.
- Scan for accidental commits in CI and pre-commit: `gitleaks`, `trufflehog`, `git-secrets`.

```bash
gitleaks detect --source . --verbose      # scan full history
gitleaks protect --staged                  # pre-commit hook, blocks before the commit lands
```

## Dependency Auditing

```bash
# Node.js
npm audit --production
npx better-npm-audit audit --level=high

# Python
pip-audit
safety check

# Go
govulncheck ./...
```

Run these in CI on every PR and block merges on critical/high findings - a vulnerability that's easy to fix today becomes much harder to trace once three more releases have built on top of it. Automate dependency bumps (Dependabot, Renovate) so patches land on a predictable cadence instead of only during an incident.

## Defense in Depth

No single control above is sufficient alone, and that's the point: input validation stops most injection, but parameterized queries stop the rest even if validation has a gap; CSP stops most XSS execution, but output encoding stops it even if CSP has a misconfigured directive. Each layer is cheap to add and assumes the others will eventually fail somewhere - the goal is that a single missed edge case doesn't turn into a full compromise.

## Checklist Before Deploy

1. All inputs validated with schema validation (allowlist semantics)
2. SQL/NoSQL queries parameterized, no string-built queries anywhere
3. Security headers set on every response, CSP enforced (not report-only)
4. HTTPS enforced with HSTS, no plain-HTTP fallback
5. Secrets externalized to a secrets manager, none in code or CI logs
6. Dependencies audited in CI, zero unresolved critical/high vulnerabilities
7. Rate limiting active on every public endpoint, strictest on auth routes
8. Tokens expire, rotate, and support revocation
9. Error responses never leak stack traces or internal identifiers
10. Security-relevant events are logged (auth failures, permission denials) without logging secrets or full request bodies
