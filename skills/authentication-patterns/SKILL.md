---
name: authentication-patterns
description: Authentication and authorization patterns including OAuth2, JWT, RBAC, session management, and PKCE flows
---

# Authentication Patterns

## Access and Refresh Tokens

```typescript
import jwt from "jsonwebtoken";

interface AccessTokenClaims {
  sub: string;
  email: string;
  roles: string[];
}

function issueTokens(user: User) {
  const accessToken = jwt.sign(
    { sub: user.id, email: user.email, roles: user.roles },
    process.env.JWT_SECRET!,
    { expiresIn: "15m", issuer: "auth-service" }
  );

  // The refresh token carries only a version counter, never roles/email -
  // roles change and shouldn't be trusted from a week-old token; every
  // refresh re-derives fresh claims from the current user record.
  const refreshToken = jwt.sign(
    { sub: user.id, tokenVersion: user.tokenVersion },
    process.env.REFRESH_SECRET!,
    { expiresIn: "7d", issuer: "auth-service" }
  );

  return { accessToken, refreshToken };
}

function verifyAccessToken(token: string): AccessTokenClaims {
  return jwt.verify(token, process.env.JWT_SECRET!, { issuer: "auth-service" }) as AccessTokenClaims;
}
```

Keep access tokens short-lived (~15 minutes) so a leaked one has a small blast radius, and put the refresh token in an `httpOnly`, `Secure`, `SameSite=Lax` (or `Strict`) cookie so client-side JavaScript - and therefore a successful XSS payload - can never read it directly.

## Auth Middleware as a Pipeline

```typescript
function authenticate(req: Request, res: Response, next: NextFunction) {
  const header = req.headers.authorization;
  if (!header?.startsWith("Bearer ")) {
    return res.status(401).json({ error: "Missing authorization header" });
  }

  try {
    req.user = verifyAccessToken(header.slice(7));
    next();
  } catch (error) {
    if (error instanceof jwt.TokenExpiredError) {
      return res.status(401).json({ error: "Token expired" });
    }
    return res.status(401).json({ error: "Invalid token" });
  }
}

// authorize(...) is a factory that returns a middleware closure - it decorates
// the route handler with a permission check without the handler itself
// needing to know anything about roles
function authorize(...allowedRoles: string[]) {
  return (req: Request, res: Response, next: NextFunction) => {
    if (!req.user) return res.status(401).json({ error: "Not authenticated" });
    if (!allowedRoles.some(role => req.user.roles.includes(role))) {
      return res.status(403).json({ error: "Insufficient permissions" });
    }
    next();
  };
}

app.get("/admin/users", authenticate, authorize("admin"), listUsers);
```

`authenticate` then `authorize` then the handler is Chain of Responsibility: each stage either handles the failure case and stops the chain, or passes the request further down. `authorize(...roles)` returning a middleware function is the Decorator pattern applied to route handlers - it wraps `listUsers` with an additional permission check without `listUsers` itself changing.

## OAuth2 Authorization Code Flow with PKCE

```typescript
import crypto from "crypto";

function generatePkcePair() {
  // 32 random bytes, base64url-encoded, is the code_verifier itself (RFC 7636
  // wants 43-128 chars from an unreserved character set - base64url satisfies that)
  const verifier = crypto.randomBytes(32).toString("base64url");
  // code_challenge = BASE64URL(SHA256(ASCII(code_verifier))) - hash the
  // string form of the verifier, not the raw bytes behind it
  const challenge = crypto.createHash("sha256").update(verifier).digest("base64url");
  return { verifier, challenge };
}

app.get("/auth/login", (req, res) => {
  const { verifier, challenge } = generatePkcePair();
  const state = crypto.randomBytes(16).toString("hex");

  // Bind both values to this browser's session so the callback can check them
  req.session.oauth = { verifier, state };

  const params = new URLSearchParams({
    response_type: "code",
    client_id: process.env.OAUTH_CLIENT_ID!,
    redirect_uri: `${process.env.APP_URL}/auth/callback`,
    scope: "openid profile email",
    code_challenge: challenge,
    code_challenge_method: "S256",
    state,
  });

  res.redirect(`${process.env.OAUTH_AUTHORIZE_URL}?${params}`);
});

app.get("/auth/callback", async (req, res) => {
  const { code, state } = req.query;
  const pending = req.session.oauth;

  // Reject unless the returned state matches what we issued. Without this
  // check an attacker can start their own login, capture the resulting
  // authorization code, and trick a victim into visiting the callback URL
  // with it - binding the victim's session to the attacker's account
  // (login CSRF). The state round trip is what closes that hole.
  if (!pending || typeof state !== "string" || state !== pending.state) {
    return res.status(400).json({ error: "Invalid OAuth state" });
  }

  const tokenResponse = await fetch(process.env.OAUTH_TOKEN_URL!, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      code: code as string,
      redirect_uri: `${process.env.APP_URL}/auth/callback`,
      client_id: process.env.OAUTH_CLIENT_ID!,
      code_verifier: pending.verifier,
    }),
  });

  const tokens = await tokenResponse.json();

  // Never use jwt.decode() here to trust the payload - it reads claims
  // without checking the signature at all, so a forged id_token with an
  // attacker-chosen `sub` would be accepted as-is. We do need to peek at the
  // *header* first, though: `getSigningKey` takes the key ID (`kid`), not
  // the token itself, and the only way to learn which key was used to sign
  // is to decode the header. That's safe because it establishes nothing
  // about the payload's authenticity - it only selects which public key to
  // try. The actual authentication happens in the `jwt.verify` call below,
  // which fails closed if the signature doesn't match.
  const unverifiedHeader = jwt.decode(tokens.id_token, { complete: true })?.header;
  if (!unverifiedHeader?.kid) {
    return res.status(400).json({ error: "Invalid ID token" });
  }
  const signingKey = await jwksClient.getSigningKey(unverifiedHeader.kid);
  const claims = jwt.verify(tokens.id_token, signingKey.getPublicKey(), {
    algorithms: ["RS256"],
    issuer: process.env.OAUTH_ISSUER,
    audience: process.env.OAUTH_CLIENT_ID,
  }) as { sub: string; email: string };

  req.session.oauth = undefined; // one-time use - don't let it be replayed
  req.session.user = { id: claims.sub, email: claims.email };
  res.redirect("/dashboard");
});
```

PKCE itself defends the code exchange (an intercepted authorization code is useless without the verifier that only this client holds); the `state` round trip defends the redirect against login CSRF; verifying the `id_token`'s signature defends against a forged identity claim. All three matter and none substitutes for another.

## RBAC

```typescript
interface Permission {
  resource: string;
  action: "create" | "read" | "update" | "delete";
}

const ROLE_PERMISSIONS: Record<string, Permission[]> = {
  viewer: [
    { resource: "posts", action: "read" },
    { resource: "comments", action: "read" },
  ],
  editor: [
    { resource: "posts", action: "create" },
    { resource: "posts", action: "read" },
    { resource: "posts", action: "update" },
    { resource: "comments", action: "create" },
    { resource: "comments", action: "read" },
  ],
  admin: [
    { resource: "*", action: "create" },
    { resource: "*", action: "read" },
    { resource: "*", action: "update" },
    { resource: "*", action: "delete" },
  ],
};

function hasPermission(roles: string[], resource: string, action: Permission["action"]): boolean {
  return roles.some(role =>
    ROLE_PERMISSIONS[role]?.some(p => (p.resource === resource || p.resource === "*") && p.action === action)
  );
}
```

Grant roles the minimum permission set they need (least privilege) - `viewer` gets read-only because that's all the role's job requires, not because someone remembered to restrict it. Check `hasPermission` both at the route layer (reject the request early, cheap) and again at the data-access layer right before the query runs (catches the case where a route was wired to the wrong check, or a resource ID lets one tenant reach another tenant's row) - defense in depth applied to authorization specifically.

## Anti-Patterns

- Storing JWTs in `localStorage` - readable by any script on the page, so one XSS bug anywhere becomes full session theft. `httpOnly` cookies are immune to this specific read.
- Sharing one symmetric (HS256) secret across services - any service that can verify a token can also forge one. Use RS256 so only the auth service holds the signing key.
- Skipping `iss`/`aud`/`exp` validation on any verification path, not just login - a token valid for one audience must not be silently accepted by another.
- Rolling a custom password hash instead of bcrypt/argon2/scrypt, which exist specifically to be slow and tunably expensive against brute force - a fast general-purpose hash (SHA-256, MD5) is the wrong tool even salted, because commodity hardware can attempt billions of guesses per second against it.
- Skipping the OAuth `state` check or verifying `id_token` with `decode()` instead of `verify()` - both look like working code until someone actively attacks the flow.
- Returning different error messages/timings for "no such user" versus "wrong password" - lets an attacker enumerate valid accounts one guess at a time.

## Checklist

- [ ] Access tokens expire in 15 minutes or less; refresh tokens are longer-lived and never carry roles/permissions directly
- [ ] Refresh tokens live in `httpOnly`, `Secure`, `SameSite` cookies, never in `localStorage`
- [ ] Passwords hashed with bcrypt/argon2/scrypt, cost factor tuned to the current hardware, never a fast general-purpose hash
- [ ] OAuth2 PKCE used for any public client (SPA, mobile); `state` generated, stored, and verified on callback
- [ ] `id_token`/JWTs verified with signature checks (`jwt.verify`, JWKS lookup), never `decode()` alone
- [ ] RBAC checks exist at both the route layer and the data-access layer
- [ ] Token revocation supported via a version counter or denylist, not just relying on expiry
- [ ] Auth error messages and timing don't reveal whether an account exists
