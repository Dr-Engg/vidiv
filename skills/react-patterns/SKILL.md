---
name: react-patterns
description: React 19 patterns including Server Components, Actions, Suspense, hooks, and component composition
---

# React Patterns

## `use()` Hook

`use()` unwraps a Promise or reads a Context value during render. It differs from every other hook in one important way: it is **not** subject to the Rules of Hooks — you can call it inside `if` blocks, loops, or after an early return, because React tracks it by call-site data dependency rather than by call order.

```tsx
import { use, Suspense } from 'react';

function UserProfile({ userPromise }: { userPromise: Promise<User> }) {
  // Suspends the component (throws the promise) until it resolves.
  const user = use(userPromise);
  return <h1>{user.name}</h1>;
}

function ThemeButton() {
  const theme = use(ThemeContext); // equivalent to useContext(ThemeContext)
  return <button style={{ background: theme.primary }}>Click</button>;
}
```

Any component that calls `use()` on a pending promise must render under a `<Suspense>` ancestor — `use()` throws the promise, and Suspense is what catches it and swaps in the fallback. Don't create the promise inside the component body on every render (that resubscribes an infinite loop of new promises); pass one down from a cache, a Server Component, or `useMemo`.

## Server Components

A Server Component runs once on the server (or at build time), produces a serialized description of its output, and ships zero of its own JavaScript to the browser. It's the default for every file in a Next.js `app/` directory that doesn't start with `'use client'`.

```tsx
// app/users/page.tsx — Server Component, no directive needed
import { UserList } from './UserList';

export default async function UsersPage() {
  const users = await fetch('https://api.example.com/users', {
    next: { revalidate: 60 },
  }).then(r => r.json());

  return <UserList users={users} />;
}

// app/users/UserList.tsx — still a Server Component; it just receives data as props
export function UserList({ users }: { users: User[] }) {
  return (
    <ul>
      {users.map(u => (
        <li key={u.id}>
          {u.name}
          <DeleteButton userId={u.id} />
        </li>
      ))}
    </ul>
  );
}
```

The tree is a mix: a Server Component can render a Client Component, but a Client Component can never import a Server Component directly (it can only receive one as `children`/props already rendered by a parent). Push `'use client'` down to the smallest leaf that actually needs `useState`, effects, or browser APIs — everything above that boundary stays server-only, which shrinks the client bundle and keeps data-fetching close to the database.

## Server Actions

A Server Action is a function marked `'use server'` that React turns into an RPC endpoint: the client calls it like a normal async function, but the call is serialized over the network and executed on the server.

```tsx
// app/actions.ts
'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';

export async function createPost(formData: FormData) {
  const title = formData.get('title') as string;
  const body = formData.get('body') as string;

  await db.insert(posts).values({ title, body });

  revalidatePath('/posts'); // invalidate the cached route so the next visit sees fresh data
  redirect('/posts');
}
```

```tsx
// app/posts/new/page.tsx
import { createPost } from '../actions';

export default function NewPostPage() {
  return (
    <form action={createPost}>
      <input name="title" required />
      <textarea name="body" required />
      <button type="submit">Create</button>
    </form>
  );
}
```

Passing a Server Action straight to `<form action={...}>` gives you a mutation that works before hydration finishes — the browser can submit it as a plain form POST if JS hasn't loaded yet, then React progressively upgrades it once it has.

## `useActionState`

`useActionState(actionFn, initialState)` wraps a Server Action (or any async action function) with pending state and a returned-state slot, so a form can show validation errors and a busy indicator without any manual `useState`/`useEffect` wiring.

```tsx
'use client';

import { useActionState } from 'react';
import { createUser } from './actions';

function SignupForm() {
  const [state, formAction, isPending] = useActionState(createUser, {
    errors: {},
    message: '',
  });

  return (
    <form action={formAction}>
      <input name="email" />
      {state.errors.email && <p>{state.errors.email}</p>}
      <button disabled={isPending}>
        {isPending ? 'Creating...' : 'Sign Up'}
      </button>
      {state.message && <p>{state.message}</p>}
    </form>
  );
}
```

`createUser` must accept `(previousState, formData)` and return the next state object — React feeds it the last returned value on every subsequent submission, the same accumulator shape as `Array.reduce`.

## `useOptimistic`

`useOptimistic(state, updateFn)` takes the *current* confirmed state and a reducer that computes an optimistic value from `(currentState, actionPayload)`. It returns `[optimisticValue, setOptimisticValue]`; calling the setter with a payload runs your reducer immediately (for the current render only) while the real mutation is still in flight, then reverts to the confirmed `state` once the surrounding transition finishes.

A common mistake is treating the setter like `useState`'s functional updater and skipping the reducer argument entirely — `useOptimistic` has no idea how to fold an action into state unless you tell it:

```tsx
'use client';

import { useOptimistic } from 'react';
import { likePost } from './actions';

function LikeButton({ count, postId }: { count: number; postId: string }) {
  const [optimisticCount, addOptimisticLike] = useOptimistic(
    count,
    (currentCount, delta: number) => currentCount + delta, // required reducer
  );

  async function handleLike() {
    addOptimisticLike(1);   // renders count+1 instantly
    await likePost(postId); // once this resolves, `count` prop updates and optimism clears
  }

  return (
    <form action={handleLike}>
      <button type="submit">{optimisticCount} Likes</button>
    </form>
  );
}
```

Without the second argument, `useOptimistic` has nothing to apply the action to — calling the setter with a value that isn't itself the next state (like `1` instead of `count + 1`) silently produces the wrong optimistic UI.

## Suspense Boundaries

```tsx
import { Suspense } from 'react';

function Dashboard() {
  return (
    <div>
      <Suspense fallback={<StatsSkeleton />}>
        <StatsPanel />
      </Suspense>
      <div className="grid grid-cols-2">
        <Suspense fallback={<ChartSkeleton />}>
          <RevenueChart />
        </Suspense>
        <Suspense fallback={<ListSkeleton />}>
          <RecentActivity />
        </Suspense>
      </div>
    </div>
  );
}
```

Each boundary is an independent unit of streaming: the server flushes the shell immediately, then streams each slower subtree's HTML down the same connection as it resolves, out of order, patching it into place client-side. One `<Suspense>` around the whole page collapses this back into "wait for the slowest child" — the same failure mode as a single blocking `await` at the top.

## Error Boundaries

```tsx
'use client';

import { Component, type ReactNode } from 'react';

class ErrorBoundary extends Component<
  { fallback: ReactNode; children: ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    reportError(error, info.componentStack);
  }

  render() {
    if (this.state.hasError) return this.props.fallback;
    return this.props.children;
  }
}
```

There is no hook equivalent — `componentDidCatch`/`getDerivedStateFromError` only exist on class components, which is why this file needs `'use client'` (a Server Component can't be a class). In Next.js, prefer the route-level `error.tsx` convention, which wires this same mechanism up for you per-segment.

## Custom Hooks

```tsx
function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer); // cancel the stale timer if `value` changes again first
  }, [value, delay]);

  return debounced;
}

function useLocalStorage<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    if (typeof window === 'undefined') return initial; // guard against server-side render
    const stored = localStorage.getItem(key);
    return stored ? JSON.parse(stored) : initial;
  });

  useEffect(() => {
    localStorage.setItem(key, JSON.stringify(value));
  }, [key, value]);

  return [value, setValue] as const;
}
```

The `typeof window === 'undefined'` guard matters even in a `'use client'` component: Next.js still server-renders client components for the initial HTML, and `localStorage` doesn't exist in that Node environment. Skipping the guard throws a `ReferenceError` on the server and only "works by accident" in a pure client-side SPA.

The guard alone doesn't make this hook hydration-safe, though: the server renders with `initial`, but the client's first render (hydration) runs the same lazy initializer with `window` now defined, so it reads `localStorage` and can produce a different value on the very render React is trying to match against the server HTML — a hydration mismatch warning, or worse, mismatched visible content. If the persisted value can differ from `initial`, render with `initial` unconditionally and move the `localStorage.getItem` read into a `useEffect` that runs post-mount and calls `setValue` then, accepting a one-frame flash of the default instead of a hydration error.

Rules for extracting a custom hook:
- Prefix with `use` so the linter can enforce Hook rules on it
- Extract once logic is duplicated across 2+ components, not preemptively
- Keep each hook to a single concern — a hook that returns five unrelated things is a component in disguise
- Return a tuple `[value, setter]` for state-like hooks, an object `{ data, error, loading }` for everything else (named fields don't require the caller to remember positional order)

## Compound Components

This is the **Compound Components** pattern: a parent owns shared state and exposes it through Context, while its statically-attached children (`Tabs.Tab`, `Tabs.Panel`) consume that context to stay in sync — without the caller ever passing `activeIndex` or `onChange` props by hand. It fits here because `Tabs.Tab` and `Tabs.Panel` are meaningless in isolation; they only make sense composed under a `<Tabs>` parent, exactly the relationship `<select>`/`<option>` have in native HTML.

```tsx
const TabsContext = createContext<{ active: number; setActive: (i: number) => void } | null>(null);

function Tabs({ children }: { children: ReactNode }) {
  const [active, setActive] = useState(0);
  return (
    // React 19: a Context object can be rendered directly as a provider,
    // no `.Provider` suffix needed.
    <TabsContext value={{ active, setActive }}>
      <div role="tablist">{children}</div>
    </TabsContext>
  );
}

Tabs.Tab = function Tab({ index, children }: { index: number; children: ReactNode }) {
  const ctx = use(TabsContext)!;
  return (
    <button
      role="tab"
      aria-selected={ctx.active === index}
      onClick={() => ctx.setActive(index)}
    >
      {children}
    </button>
  );
};

Tabs.Panel = function Panel({ index, children }: { index: number; children: ReactNode }) {
  const ctx = use(TabsContext)!;
  if (ctx.active !== index) return null;
  return <div role="tabpanel">{children}</div>;
};

// Usage
<Tabs>
  <Tabs.Tab index={0}>Profile</Tabs.Tab>
  <Tabs.Tab index={1}>Settings</Tabs.Tab>
  <Tabs.Panel index={0}><ProfileForm /></Tabs.Panel>
  <Tabs.Panel index={1}><SettingsForm /></Tabs.Panel>
</Tabs>
```

This sketch is deliberately about the state-sharing mechanism, not a complete tablist: a real `role="tab"` implementation also needs arrow-key navigation between tabs and a roving `tabIndex` (only the active tab is a Tab stop; the rest are `-1`) per the WAI-ARIA APG tabs pattern — see `accessibility-wcag` for that wiring. Shipping `role`/`aria-selected` without it gives assistive tech a widget that announces as a tablist but doesn't behave like one on the keyboard.

## Performance Rules

- **Don't create new objects/arrays/functions inline in JSX props** passed to memoized children — `<Child style={{ color: 'red' }} />` allocates a new object every render, so `React.memo`'s shallow prop comparison (`Object.is` per key) always sees a changed reference and re-renders anyway, even though nothing meaningful changed.
- **`React.memo` costs a shallow comparison of every prop on every parent render**, in exchange for skipping the child's render + reconciliation of its subtree. It's a net win only when "cost to re-render the subtree" > "cost to compare the props" — profile first; wrapping a `<span>{count}</span>` in `memo` is pure overhead.
- **`useMemo`/`useCallback` trade a dependency-array comparison (O(k) in the number of deps) for skipping a recomputation** — worth it for genuinely expensive derivations (sorting, filtering large arrays) or for keeping a reference stable so a memoized child or an effect's dependency array doesn't fire unnecessarily. Wrapping trivial arithmetic in `useMemo` just adds the comparison cost with nothing to save.
- **Changing a component's `key` forces React's reconciler to treat it as a brand-new element** (unmount the old instance, mount a fresh one) rather than diffing it against the previous tree — the standard way to intentionally reset all internal state (e.g., `<Form key={draftId} />` when switching drafts) without writing manual reset logic.
- **Colocate state as close as possible to where it's read.** State lifted higher than necessary widens the subtree that re-renders on every update; state pushed down shrinks the blast radius to just the component(s) that need it.
- **Avoid prop drilling past 1–2 levels.** Beyond that, reach for Context (broadcast to many descendants) or component composition (pass already-rendered JSX as `children` so intermediate layers never see the prop at all).
