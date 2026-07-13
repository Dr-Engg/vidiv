---
name: frontend-excellence
description: Modern frontend patterns for React Server Components, performance optimization, and Core Web Vitals
---

# Frontend Excellence

## React Server Components

Server Components render to a serialized tree on the server and are sent to the browser as HTML plus a lightweight description — never as the component's own JavaScript. That's the core trade: they can talk to a database or an internal API directly (nothing to secure on the client, no API route to write), but they give up any ability to hold state or respond to events.

```tsx
// app/products/page.tsx (Server Component by default)
async function ProductsPage() {
  const products = await db.query("SELECT * FROM products WHERE active = true");
  return (
    <main>
      <h1>Products</h1>
      <ProductList products={products} />
      <AddToCartButton />  {/* Client Component */}
    </main>
  );
}
```

Rules that follow from where a Server Component executes:
- No `useState`, `useEffect`, or any browser-only API — there's no browser to run them in
- Anything interactive needs `'use client'` at the top of its own file
- Props crossing the Server → Client boundary must be serializable (plain data, no functions, no class instances, no `Date` unless serialized) because they're transmitted, not called
- Keep the `'use client'` boundary as deep in the tree as possible — every component above it stays server-only and out of the client bundle

## Streaming SSR

```tsx
import { Suspense } from 'react';

export default function Dashboard() {
  return (
    <div>
      <Header />  {/* renders immediately */}
      <Suspense fallback={<ChartSkeleton />}>
        <AnalyticsChart />  {/* streams in whenever its data resolves */}
      </Suspense>
      <Suspense fallback={<TableSkeleton />}>
        <RecentOrders />  {/* streams independently of AnalyticsChart */}
      </Suspense>
    </div>
  );
}
```

Without streaming, the server can't send *any* HTML until the slowest data source on the page resolves — the whole response blocks on the maximum of every fetch. Each `Suspense` boundary turns that into a race instead of a chain: the shell (`<Header>`) flushes on the first byte, and each slow subtree patches into the DOM the moment its own data is ready, independent of the others. Fewer, coarser boundaries mean less granular streaming — one boundary around the whole page is functionally the same as no streaming at all.

## Code Splitting

```tsx
'use client';

import dynamic from 'next/dynamic';

const HeavyEditor = dynamic(() => import('@/components/Editor'), {
  loading: () => <EditorSkeleton />,
  ssr: false, // skip server rendering for this chunk entirely
});

const AdminPanel = dynamic(() => import('@/components/AdminPanel'));
```

`ssr: false` only works inside a Client Component — the App Router rejects it if you call `dynamic(..., { ssr: false })` from a Server Component, since "don't render this on the server" is meaningless for something that only ever runs on the server. If the component you're splitting doesn't need `ssr: false`, it can live in either.

The underlying trade-off is bundle size vs. flexibility: a dynamically imported chunk doesn't block the initial page's JS parse/execute time (better Time-to-Interactive and INP), but the first time a user actually needs it, they pay a network round trip and a brief loading state that a bundled-in component wouldn't have. Split things that are conditionally rendered or rarely used per session — not the components on the critical initial view.

Good candidates:
- Anything gated behind an interaction (modals, drawers, admin-only panels)
- Heavy third-party libraries (rich text editors, chart libraries, map SDKs)
- Below-the-fold sections a user may never scroll to

## Bundle Optimization

```javascript
// next.config.js
module.exports = {
  experimental: {
    optimizePackageImports: ['lucide-react', '@heroicons/react', 'lodash-es'],
  },
};
```

Checklist:
- Run `npx next build` and read the per-route First Load JS in the output
- Use `@next/bundle-analyzer` to find which dependency is actually large
- Replace `moment` with `date-fns` or `dayjs` — `moment` alone can be ~200KB before your code adds anything
- Import the specific function, not the whole library: `import { debounce } from 'lodash-es/debounce'`
- Prefer CSS (`transition`/`animation`) over JS-driven animation where possible — it runs off the main thread and ships no runtime code
- Import icons individually so bundlers can tree-shake the rest: `import { Search } from 'lucide-react'`

## Core Web Vitals Targets

| Metric | Good | Needs Improvement | Poor |
|--------|------|------|------|
| LCP (Largest Contentful Paint) | ≤2.5s | 2.5–4.0s | >4.0s |
| INP (Interaction to Next Paint) | ≤200ms | 200–500ms | >500ms |
| CLS (Cumulative Layout Shift) | ≤0.1 | 0.1–0.25 | >0.25 |

INP replaced FID as the Core Web Vitals responsiveness metric in March 2024 — FID only measured the delay before an event handler *started*; INP measures the full time until the *next paint* the interaction produces, which better captures janky handlers and long tasks that FID missed entirely.

## LCP Optimization

- Preload the hero/LCP image: `<link rel="preload" as="image" href="..." />`
- Set the `priority` prop on the above-the-fold `next/image` (this preloads it and skips lazy-loading)
- Inline critical CSS; defer stylesheets that only affect below-the-fold content
- Avoid client-side rendering the above-the-fold content — a component that has to mount, fetch, and re-render before showing anything delays LCP by definition
- Set explicit `width`/`height` (or `aspect-ratio`) so the image's box is reserved before it downloads

## Image Optimization

```tsx
import Image from 'next/image';

<Image
  src="/hero.jpg"
  alt="Descriptive alt text"
  width={1200}
  height={630}
  priority              // preload for the LCP image; opts out of lazy-loading
  sizes="(max-width: 768px) 100vw, 50vw"
  placeholder="blur"
  blurDataURL={base64}  // tiny inline placeholder shown while the real image loads
/>
```

- `next/image` (or an equivalent) serves modern formats (WebP/AVIF) and generates a responsive `srcset`, so the browser picks the smallest image that satisfies the rendered size
- Set `sizes` accurately — without it, the browser has to assume the image might render at full viewport width and downloads a needlessly large variant
- `placeholder="blur"` improves *perceived* load time without changing the real LCP number
- Images default to lazy-loading (deferred until near the viewport); this is why `priority` is required to opt an LCP image *out* of that default

**Why deferred/lazy loading is the right strategy, algorithmically:** the browser doesn't know which images the user will actually scroll to, so eagerly fetching all N images on the page wastes O(N) requests and bandwidth up front, most of which the user may never see. Lazy-loading (via the native `loading="lazy"` attribute or an `IntersectionObserver`) fetches only the images that enter (or approach) the viewport — cost becomes O(viewed images), not O(total images). An `IntersectionObserver` is also strictly cheaper than the older pattern of a scroll-event listener that recomputes every image's bounding box on every scroll tick (O(images) work per scroll event, often dozens of times a second); the observer instead gets an async callback only when an element's intersection ratio actually crosses a threshold, off the scroll hot path entirely.

## Font Loading Strategy

```tsx
// app/layout.tsx
import { Inter } from 'next/font/google';

const inter = Inter({
  subsets: ['latin'],
  display: 'swap',       // show the fallback font immediately instead of invisible text
  preload: true,
  variable: '--font-inter',
});

export default function RootLayout({ children }) {
  return (
    <html className={inter.variable}>
      <body>{children}</body>
    </html>
  );
}
```

- `next/font` downloads the font file(s) at build time and serves them from your own domain automatically — there is no runtime request to Google's servers and no extra DNS lookup to configure; this self-hosting is the point of using `next/font/google` instead of a `<link>` to `fonts.googleapis.com`
- `display: 'swap'` avoids the "invisible text" flash (FOIT) at the cost of a visible font swap once the real font loads (FOUT) — for most content, showing readable text immediately is the better trade
- Limit to 1–2 font families; each additional family is another file the browser must fetch before that text can render in its final font

## CLS Prevention

- Always set `width`/`height` (or `aspect-ratio`) on images and videos so their box exists before the asset loads
- Reserve space with `min-height` for content that loads asynchronously (ads, embeds, comment widgets)
- Never insert content above what's already rendered after the initial load — appending below existing content doesn't shift anything; inserting above does
- `contain: layout` scopes a component's layout effects to itself, so its internal size changes don't force the rest of the page to recompute layout

## Performance Monitoring

```typescript
import { onCLS, onINP, onLCP } from 'web-vitals';

onCLS(console.log);
onINP(console.log);
onLCP(console.log);
```

Lab tools (Lighthouse, `next build` output) measure one synthetic run on one machine. Field data — real users, real devices, real network conditions — is what Core Web Vitals scoring in Search Console actually uses, so wire up `web-vitals` (or a RUM provider) to capture it rather than optimizing purely against a lab score.
