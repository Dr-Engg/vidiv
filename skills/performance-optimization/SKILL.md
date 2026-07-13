---
name: performance-optimization
description: Web performance optimization including bundle analysis, lazy loading, caching strategies, and Core Web Vitals
---

# Performance Optimization

## Code Splitting

```typescript
// Route-level split: Dashboard's code isn't downloaded until the user
// actually navigates there, trading a later network request for a smaller
// initial bundle
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Settings = lazy(() => import("./pages/Settings"));

function App() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Routes>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
    </Suspense>
  );
}
```

```javascript
// vite.config.ts - group rarely-changing vendor code into its own chunk so
// it stays cached across deploys even when app code changes
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ["react", "react-dom"],
          charts: ["recharts", "d3"],
          editor: ["@monaco-editor/react"],
        },
      },
    },
  },
});
```

```bash
npx vite-bundle-visualizer
npx source-map-explorer dist/assets/*.js
```

The tradeoff to make explicitly: every split point adds a network round trip the first time that code path is hit, so splitting too finely (one chunk per component) trades a large initial bundle for a slow, chatty first interaction with that feature. Split at boundaries the user only crosses occasionally (routes, a rarely-opened settings modal, a heavy chart library), not at every component boundary.

## Image Loading

```tsx
import Image from "next/image";

function ProductImage({ src, alt }: { src: string; alt: string }) {
  return (
    <Image
      src={src}
      alt={alt}
      width={800}
      height={600}
      sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 33vw"
      placeholder="blur"
      blurDataURL={generateBlurHash(src)}
      loading="lazy"
    />
  );
}
```

```html
<!-- Explicit width/height reserves layout space before the image loads,
     which is what actually prevents layout shift - loading="lazy" alone
     does not -->
<img
  src="product.webp"
  alt="Product photo"
  width="800"
  height="600"
  loading="lazy"
  decoding="async"
/>

<!-- The single largest image on the page (usually the LCP candidate)
     should be preloaded and NOT lazy-loaded - lazy-loading it delays the
     metric it's most likely to define -->
<link rel="preload" as="image" href="/hero.webp" fetchpriority="high" />
```

## Cache-Control Strategy

```typescript
function setCacheHeaders(res: Response, options: CacheOptions) {
  if (options.immutable) {
    // Safe only because the URL includes a content hash - a new build
    // produces a new filename, so "cache forever" can never serve stale bytes
    res.setHeader("Cache-Control", "public, max-age=31536000, immutable");
    return;
  }

  if (options.revalidate) {
    // max-age=0 forces the browser to revalidate every time, but s-maxage
    // lets the CDN serve a shared copy for `revalidate` seconds, and
    // stale-while-revalidate lets the CDN serve last known good content
    // immediately while it refetches in the background - trading a bounded
    // window of staleness for zero added latency on cache hits
    res.setHeader(
      "Cache-Control",
      `public, max-age=0, s-maxage=${options.revalidate}, stale-while-revalidate=${options.staleWhileRevalidate ?? 86400}`
    );
    return;
  }

  res.setHeader("Cache-Control", "no-cache, no-store, must-revalidate");
}

app.use("/assets", (req, res, next) => { setCacheHeaders(res, { immutable: true }); next(); });
app.use("/api", (req, res, next) => { setCacheHeaders(res, { revalidate: 60, staleWhileRevalidate: 3600 }); next(); });
```

## Virtualizing Large Lists

```tsx
import { useVirtualizer } from "@tanstack/react-virtual";

function VirtualList({ items }: { items: Item[] }) {
  const parentRef = useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: items.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 50,
    overscan: 5, // render a few extra rows outside the viewport so fast scrolls don't flash blank rows
  });

  return (
    <div ref={parentRef} style={{ height: "600px", overflow: "auto" }}>
      <div style={{ height: `${virtualizer.getTotalSize()}px`, position: "relative" }}>
        {virtualizer.getVirtualItems().map((row) => (
          <div
            key={row.key}
            style={{ position: "absolute", top: 0, transform: `translateY(${row.start}px)`, height: `${row.size}px`, width: "100%" }}
          >
            <ItemRow item={items[row.index]} />
          </div>
        ))}
      </div>
    </div>
  );
}
```

This is the sliding-window technique applied to the DOM: rendering all `n` rows costs O(n) DOM nodes and layout work regardless of how many are visible, while a virtualizer only ever mounts the O(k) rows currently in (or just outside) the viewport and repositions them as the window scrolls - `k` stays roughly constant no matter how large `n` grows. For a 10,000-row list that's the difference between 10,000 live DOM nodes and about 15-20.

## Core Web Vitals

```typescript
import { onCLS, onINP, onLCP } from "web-vitals";

function sendMetric(metric: { name: string; value: number; id: string }) {
  navigator.sendBeacon("/api/vitals", JSON.stringify(metric));
}

onCLS(sendMetric);
onINP(sendMetric);
onLCP(sendMetric);
```

- **LCP** (Largest Contentful Paint) - good: < 2.5s. Usually bottlenecked by server response time or a late-discovered hero image; preload the LCP resource and speed up TTFB.
- **INP** (Interaction to Next Paint) - good: < 200ms. Caused by long synchronous tasks blocking the main thread during a click/keypress; break up long work and yield with `requestIdleCallback` or `scheduler.yield`.
- **CLS** (Cumulative Layout Shift) - good: < 0.1. Caused by content whose size isn't known until it loads (images, ads, injected banners); reserve the space up front with explicit dimensions.

`sendBeacon` matters here specifically because these metrics are usually reported as the user is navigating away - a normal `fetch` can get cancelled mid-flight when the page unloads, while a beacon is guaranteed to be queued by the browser before that happens.

## Anti-Patterns

- Shipping the entire app as one bundle instead of splitting by route
- Serving originals instead of WebP/AVIF, with no responsive `sizes`
- Omitting `width`/`height` on images, letting layout shift once they load
- `Cache-Control: no-cache` on hashed, immutable static assets that could safely cache for a year
- Rendering thousands of live DOM nodes for a list instead of virtualizing
- Long synchronous computations on the main thread blocking input handling

## Checklist

- [ ] Routes lazy-loaded via `import()` + `Suspense`; vendor code split into its own cacheable chunk
- [ ] Images served as WebP/AVIF with responsive `sizes`, explicit `width`/`height`
- [ ] The LCP candidate is preloaded with `fetchpriority="high"`, not lazy-loaded
- [ ] Immutable, content-hashed assets cached for a year; dynamic API responses use `stale-while-revalidate`
- [ ] Lists over ~100 items are virtualized
- [ ] LCP, INP, and CLS are measured in production, not just in synthetic lab tests
- [ ] No long synchronous task blocks the main thread during user interaction
