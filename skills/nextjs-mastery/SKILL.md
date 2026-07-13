---
name: nextjs-mastery
description: Next.js 14+ App Router patterns including RSC, ISR, middleware, parallel routes, and data fetching
---

# Next.js Mastery

## App Router Structure

```
app/
  layout.tsx              # Root layout (wraps all pages)
  page.tsx                # Home route /
  loading.tsx             # Route-level Suspense fallback
  error.tsx               # Route-level error boundary
  not-found.tsx           # Custom 404
  (marketing)/
    about/page.tsx        # /about — grouped for organization, doesn't add a URL segment
  dashboard/
    layout.tsx            # Nested layout for /dashboard/*
    page.tsx              # /dashboard
    @analytics/page.tsx   # Parallel route slot
    @activity/page.tsx    # Parallel route slot
    settings/
      page.tsx            # /dashboard/settings
  api/
    webhooks/route.ts     # Route handler (POST /api/webhooks)
```

Route groups `(name)` let you colocate files or apply a layout to a subset of routes without that name showing up in the URL. Parallel routes `@slot` render two or more pages into the same layout simultaneously — each slot has its own `loading.tsx`/`error.tsx` and streams independently, which is how dashboards show a chart and an activity feed that load at different speeds without either one blocking the other.

## Server Components and Data Fetching

```tsx
import { Suspense } from "react";
import { notFound } from "next/navigation";

async function ProductPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const product = await db.product.findUnique({ where: { id } });

  if (!product) notFound();

  return (
    <div>
      <h1>{product.name}</h1>
      <p>{product.description}</p>
      <Suspense fallback={<ReviewsSkeleton />}>
        <Reviews productId={id} />
      </Suspense>
    </div>
  );
}

async function Reviews({ productId }: { productId: string }) {
  const reviews = await db.review.findMany({ where: { productId } });
  return (
    <ul>
      {reviews.map(r => <li key={r.id}>{r.text} - {r.rating}/5</li>)}
    </ul>
  );
}
```

Server Components are the default in `app/`. They run only on the server, can query a database or filesystem directly, and never ship their own code to the client bundle.

`params` and `searchParams` being a `Promise` you must `await` is a **Next.js 15+ API** (part of the broader move to make request-bound data lazy/async so Next can render more of the page before the request is fully known). On Next.js 14 and earlier, `params` is a plain synchronous object (`{ id: string }`, no `await`) — check your installed version before copying this signature verbatim.

## Rendering Strategy: SSG vs SSR vs ISR

These are the three points on one spectrum — how often the HTML for a route gets regenerated — and the choice is a straight trade between **freshness** and **time-to-first-byte / server cost**:

- **Static (SSG)** — the page is rendered once at build time and served as a static file forever. Fastest possible TTFB (no server work per request, cacheable at the edge), but content is only as fresh as the last deploy.
- **Server-rendered (SSR)** — the page is rendered on every request (`export const dynamic = 'force-dynamic'`, or simply reading request-specific data like cookies). Always fresh, but every request pays full render latency and database load.
- **Incremental Static Regeneration (ISR)** — the page is served like a static file, but Next revalidates it in the background after `revalidate` seconds (or on-demand via a tag/path). The *first* user after the window expires still gets the stale page instantly while a fresh one regenerates behind them (stale-while-revalidate), so steady-state latency matches SSG while content lags reality by at most one revalidation window.

Pick SSG for content that changes on a deploy cadence (marketing pages, docs), ISR for content that changes occasionally but doesn't need per-request accuracy (product catalogs, blog posts), and SSR for anything that must reflect the exact current state at request time (a live cart, an authenticated dashboard).

```tsx
export const revalidate = 3600; // regenerate at most once per hour

async function BlogPage() {
  const posts = await fetch("https://api.example.com/posts", {
    next: { revalidate: 3600, tags: ["posts"] },
  }).then(r => r.json());

  return <PostList posts={posts} />;
}
```

```tsx
import { revalidateTag, revalidatePath } from "next/cache";

export async function createPost(formData: FormData) {
  "use server";
  await db.post.create({ data: { title: formData.get("title") as string } });
  revalidateTag("posts");   // invalidate every fetch tagged "posts", wherever it's called from
  revalidatePath("/blog");  // invalidate the cached render of this specific route
}
```

**Caching-default gotcha across versions:** in Next.js 14 and earlier, a plain `fetch()` inside a Server Component was cached indefinitely by default (equivalent to `{ cache: 'force-cache' }`) unless you opted out with `{ cache: 'no-store' }`. Starting in Next.js 15, `fetch` is **uncached by default** — you now opt *in* to caching with `{ cache: 'force-cache' }` or `{ next: { revalidate } }`. Upgrading major versions without checking this silently changes a "cached" app into one that refetches on every request, or vice versa.

## Middleware

```typescript
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const token = request.cookies.get("session")?.value;

  if (request.nextUrl.pathname.startsWith("/dashboard") && !token) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  const response = NextResponse.next();
  response.headers.set("x-request-id", crypto.randomUUID());
  return response;
}

export const config = {
  matcher: ["/dashboard/:path*", "/api/:path*"],
};
```

Middleware runs before every request matched by `config.matcher`, on the Edge runtime by default — it has no Node.js APIs and no direct database access, so it's meant for cheap, stateless decisions (auth redirects, header injection, A/B bucketing), not business logic. A slow middleware function adds its latency to *every single matched request*, including ones that don't need it, so scope the matcher as tightly as the routes actually require.

## Server Actions with Validation

```tsx
"use server";

import { z } from "zod";
import { revalidatePath } from "next/cache";

const schema = z.object({
  email: z.string().email(),
  name: z.string().min(2).max(100),
});

export async function updateProfile(prevState: any, formData: FormData) {
  const parsed = schema.safeParse(Object.fromEntries(formData));
  if (!parsed.success) {
    return { errors: parsed.error.flatten().fieldErrors };
  }

  await db.user.update({
    where: { email: parsed.data.email },
    data: { name: parsed.data.name },
  });

  revalidatePath("/profile");
  return { success: true };
}
```

`updateProfile` takes `(prevState, formData)` specifically so it can be passed straight to `useActionState` on the client — the action *is* the reducer. Never trust `formData` as already-validated just because it came from your own form; a Server Action is a public HTTP endpoint like any other, reachable by anyone who can construct the right POST body, so validation belongs in the action, not just in the client-side form.

## Anti-Patterns

- Adding `'use client'` to a top-level layout or page "just in case" — it forces every descendant to become part of the client bundle even if none of them need interactivity
- Fetching data with `useEffect` in a Client Component when the same data could be fetched once, on the server, in the Server Component that renders it
- Wrapping an entire page in one `<Suspense>` — it degrades to "wait for the slowest piece," discarding the benefit of independent streaming
- Doing database queries, external API calls, or anything beyond header/cookie/redirect logic inside middleware
- Ignoring the `loading.tsx` / `error.tsx` file conventions and hand-rolling the same Suspense/error-boundary wiring per route
- Assuming `fetch` caching behavior is the same across Next.js major versions (see the caching-default note above)

## Checklist

- [ ] Server Components used by default; `'use client'` only on interactive leaves
- [ ] Rendering strategy (static/ISR/SSR) chosen per-route based on actual freshness requirements, not habit
- [ ] `<Suspense>` boundaries wrap independent async sections, not the whole page
- [ ] `loading.tsx` and `error.tsx` exist for key routes
- [ ] Middleware matcher is scoped tightly and contains no heavy logic
- [ ] Server Actions validate input (e.g., with Zod) before touching the database
- [ ] `revalidateTag`/`revalidatePath` called after every mutation that affects cached reads
- [ ] Route groups and parallel routes used where they simplify layout composition
