---
name: typescript-advanced
description: Advanced TypeScript patterns including generics, conditional types, mapped types, template literals, and type guards
---

# TypeScript Advanced

## Generics with Constraints

```typescript
interface HasId {
  id: string;
}

function findById<T extends HasId>(items: T[], id: string): T | undefined {
  return items.find(item => item.id === id);
}

function groupBy<T, K extends string | number>(
  items: T[],
  keyFn: (item: T) => K
): Record<K, T[]> {
  return items.reduce((acc, item) => {
    const key = keyFn(item);
    (acc[key] ??= []).push(item); // create the bucket on first hit, then push
    return acc;
  }, {} as Record<K, T[]>);
}

type ApiResponse<T> = {
  data: T;
  meta: { page: number; total: number };
};

async function fetchApi<T>(url: string): Promise<ApiResponse<T>> {
  const res = await fetch(url);
  return res.json() as Promise<ApiResponse<T>>; // fetch's .json() returns `any` — assert the shape you expect
}
```

`extends HasId` restricts `T` to whatever `findById` actually needs, without forcing
callers into a nominal base class — `groupBy` is the same idea generalized to the
key type. This is structural, not runtime, safety: it only checks what you told the
compiler is true, so `fetchApi<T>` is still an assertion, not a guarantee — pair it
with a runtime validator (zod, a hand-written type guard) at any boundary where the
response shape isn't fully under your control.

## Conditional Types

```typescript
type IsString<T> = T extends string ? true : false;

type Flatten<T> = T extends Array<infer U> ? U : T;

type UnwrapPromise<T> = T extends Promise<infer U> ? UnwrapPromise<U> : T;

type ReturnOf<T> = T extends (...args: any[]) => infer R ? R : never;

// Recursively peel path segments off a route pattern to collect param names
type ExtractRouteParams<T extends string> =
  T extends `${string}:${infer Param}/${infer Rest}`
    ? Param | ExtractRouteParams<Rest>
    : T extends `${string}:${infer Param}`
      ? Param
      : never;

type Params = ExtractRouteParams<"/users/:userId/posts/:postId">;
// "userId" | "postId"
```

`infer` lets a conditional type *capture* a piece of the matched shape instead of
just branching on it — that's what turns `Flatten`/`UnwrapPromise` from a yes/no
check into an extractor. `ExtractRouteParams` is the same mechanism recursing over a
template literal's structure at the type level, so a router's param object type can
be derived from the route string itself instead of hand-maintained in parallel.

## Mapped Types

```typescript
type Readonly2<T> = { readonly [K in keyof T]: T[K] };
type Optional<T> = { [K in keyof T]?: T[K] };
type Nullable<T> = { [K in keyof T]: T[K] | null };

// Key remapping with `as`: keep only the properties whose value type matches V
type PickByType<T, V> = {
  [K in keyof T as T[K] extends V ? K : never]: T[K];
};

interface User {
  id: string;
  name: string;
  age: number;
  active: boolean;
}

type StringFields = PickByType<User, string>; // { id: string; name: string }

// Derive an event-handler map from a data shape: { login: User } -> { onLogin: (v: User) => void }
type EventMap<T> = {
  [K in keyof T as `on${Capitalize<string & K>}`]: (value: T[K]) => void;
};

type UserEvents = EventMap<{ login: User; logout: string }>;
```

`string & K` is needed because `K` (from `keyof T`) can include `number | symbol`,
and `Capitalize` only accepts `string` — intersecting with `string` narrows `K` to
its string-compatible part before the template literal is built.

## Discriminated Unions

```typescript
type Result<T, E = Error> =
  | { ok: true; value: T }
  | { ok: false; error: E };

function divide(a: number, b: number): Result<number, string> {
  if (b === 0) return { ok: false, error: "division by zero" };
  return { ok: true, value: a / b };
}

const result = divide(10, 2);
if (result.ok) {
  console.log(result.value);   // narrowed to { ok: true; value: number }
} else {
  console.error(result.error); // narrowed to { ok: false; error: string }
}

type Shape =
  | { kind: "circle"; radius: number }
  | { kind: "rect"; width: number; height: number }
  | { kind: "triangle"; base: number; height: number };

function assertNever(x: never): never {
  throw new Error(`unreachable: ${JSON.stringify(x)}`);
}

function area(shape: Shape): number {
  switch (shape.kind) {
    case "circle": return Math.PI * shape.radius ** 2;
    case "rect": return shape.width * shape.height;
    case "triangle": return 0.5 * shape.base * shape.height;
    default: return assertNever(shape); // if a new Shape variant is added, this line stops compiling
  }
}
```

`Result<T, E>` is a tagged union (the "Result"/"Either" idiom from functional
languages, not the Strategy pattern — there's no interchangeable algorithm here,
just a sum type modeling an outcome) for representable failure without exceptions:
callers are forced by the type system to check `ok` before touching `value`, unlike
a thrown error that's invisible in the function's signature. The `default:
assertNever(shape)` line is what actually buys you exhaustiveness — without it,
adding a fourth `Shape` variant compiles fine and silently falls through `area`
returning `undefined`; with it, the missing case is a compile error at the call site
where `shape` no longer narrows to `never`.

## Type Guards

```typescript
function isNonNull<T>(value: T | null | undefined): value is T {
  return value != null;
}

const values = [1, null, 2, undefined, 3].filter(isNonNull); // number[], not (number | null | undefined)[]

function hasProperty<K extends string>(
  obj: unknown,
  key: K
): obj is Record<K, unknown> {
  return typeof obj === "object" && obj !== null && key in obj;
}
```

A type guard's `value is T` return annotation is a promise you're making to the
compiler — the runtime check must actually justify the narrowing, or you've built a
type-safe-looking hole. `Array.prototype.filter` only preserves the narrowed type
when the predicate uses a `value is T` signature like `isNonNull`; a plain
`x => x != null` filters the same values at runtime but leaves the array's static
type unchanged.

## Utility Type Combinations

```typescript
type DeepPartial<T> = {
  [K in keyof T]?: T[K] extends object ? DeepPartial<T[K]> : T[K];
};

type StrictOmit<T, K extends keyof T> = Pick<T, Exclude<keyof T, K>>;

// At least one of the given keys must be present; the rest stay optional
type RequireAtLeastOne<T, Keys extends keyof T = keyof T> = Pick<T, Exclude<keyof T, Keys>> &
  { [K in Keys]-?: Required<Pick<T, K>> & Partial<Pick<T, Exclude<Keys, K>>> }[Keys];

type UpdateUserInput = RequireAtLeastOne<{ name: string; email: string; age: number }>;
// valid: { name: string } | { email: string } | { age: number } | any combo — but not {}
```

`StrictOmit` differs from the built-in `Omit` only in that `K` is constrained to
`keyof T`, so a typo'd key name (e.g. omitting `"naem"`) is a compile error instead
of silently doing nothing — prefer it over `Omit` whenever `T` is a type you own.

## Anti-Patterns

- `any` where `unknown` plus a type guard would force the caller to actually narrow.
- Reaching for `as` when a type guard is available — an assertion silences the
  checker without verifying anything at runtime.
- Generic signatures with three or more type parameters that exist only to thread
  values through, rather than to constrain a real relationship between inputs and output.
- Result-like data modeled as loose optional fields instead of a discriminated union
  — it lets `{ ok: true, error: "oops" }` exist, which a union rules out structurally.
- `enum` for a fixed set of string values — a union of string literals gets you the
  same exhaustiveness checking with simpler emitted JS and no reverse mapping.
- `strictNullChecks` (or `strict`) left off in `tsconfig.json` — most of the guards
  above are unenforced without it.

## Checklist

- [ ] `strict: true` in `tsconfig.json`
- [ ] `unknown`, not `any`, for data whose shape isn't yet verified
- [ ] Type guards do a real runtime check that matches their `is` claim
- [ ] Discriminated unions model result/state types, with a `never`-checked exhaustive switch
- [ ] Generic constraints (`extends`) encode the actual requirement, not just "any type"
- [ ] Mapped types derive related shapes from one source of truth instead of duplicating fields
- [ ] `Pick` / `Omit` / `Partial` preferred over hand-retyping a subset of a shape
- [ ] Template literal types used where string patterns (routes, event names) need enforcement
