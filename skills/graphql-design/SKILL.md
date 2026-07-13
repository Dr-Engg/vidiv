---
name: graphql-design
description: GraphQL schema design, resolver patterns, subscriptions, DataLoader for N+1 prevention, and error handling
---

# GraphQL Design

## Schema Design

```graphql
type Query {
  user(id: ID!): User
  users(filter: UserFilter, first: Int = 20, after: String): UserConnection!
}

type Mutation {
  createUser(input: CreateUserInput!): CreateUserPayload!
  updateUser(id: ID!, input: UpdateUserInput!): UpdateUserPayload!
}

type Subscription {
  orderStatusChanged(orderId: ID!): Order!
}

type User {
  id: ID!
  email: String!
  name: String!
  orders(first: Int = 10, after: String): OrderConnection!
  createdAt: DateTime!
}

input CreateUserInput {
  email: String!
  name: String!
}

type CreateUserPayload {
  user: User
  errors: [UserError!]!
}

type UserError {
  field: String!
  message: String!
}

type UserConnection {
  edges: [UserEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

type UserEdge {
  node: User!
  cursor: String!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}
```

Two conventions worth keeping even outside a strict Relay client: cursor-based connections for anything paginated, and mutations that return a payload object with both the result and a typed error list instead of throwing. The payload shape means a partially-expected failure (duplicate email, validation error) is data the client can render a form error from, rather than a top-level GraphQL error that wipes out the rest of the response.

## Resolvers

```typescript
const resolvers: Resolvers = {
  Query: {
    user: async (_, { id }, ctx) => {
      return ctx.dataloaders.user.load(id);
    },
    users: async (_, { filter, first, after }, ctx) => {
      const cursor = after ? decodeCursor(after) : undefined;
      const where = buildFilter(filter);
      const users = await ctx.db.user.findMany({
        where,
        take: first + 1,
        // skip the cursor row itself — without this, the record the
        // cursor points at comes back as the first row of the next page,
        // duplicating it across two pages
        skip: cursor ? 1 : 0,
        cursor: cursor ? { id: cursor } : undefined,
        orderBy: { createdAt: "desc" },
      });

      const hasNextPage = users.length > first;
      const edges = users.slice(0, first).map(user => ({
        node: user,
        cursor: encodeCursor(user.id),
      }));

      return {
        edges,
        pageInfo: {
          hasNextPage,
          endCursor: edges[edges.length - 1]?.cursor ?? null,
        },
        // totalCount is a separate COUNT query, deliberately not part of the
        // take:first+1 lookahead trick above — that trick only tells you
        // whether *another page* exists, not how many rows match in total.
        // Only run this when the client actually selects totalCount (check
        // GraphQLResolveInfo.fieldNodes) — it's an extra full-table-matching
        // count on every request otherwise.
        totalCount: await ctx.db.user.count({ where }),
      };
    },
  },

  Mutation: {
    createUser: async (_, { input }, ctx) => {
      const existing = await ctx.db.user.findUnique({ where: { email: input.email } });
      if (existing) {
        return { user: null, errors: [{ field: "email", message: "Already taken" }] };
      }
      const user = await ctx.db.user.create({ data: input });
      return { user, errors: [] };
    },
  },

  User: {
    orders: async (parent, { first, after }, ctx) => {
      return ctx.dataloaders.userOrders.load({ userId: parent.id, first, after });
    },
  },
};
```

Fetching `take: first + 1` and checking whether that extra row came back is what makes `hasNextPage` correct without a separate `COUNT(*)` query — you already paid for the one extra row, so use it instead of a second round trip.

## DataLoader: Batching to Eliminate N+1

A naive resolver for `User.orders` issues one query per parent `User` in the result set — for a list of N users, that's O(N) round trips to the database, each paying full network latency on top of the query itself. DataLoader collapses this to O(1) queries per resolver field per request: it collects every `.load(key)` call made during the current tick of the event loop, then invokes your batch function once with all the keys — one query with `WHERE id IN (...)`, O(number of unique keys) work in the database instead of O(number of calls).

```typescript
import DataLoader from "dataloader";

function createLoaders(db: Database) {
  return {
    user: new DataLoader<string, User>(async (ids) => {
      const users = await db.user.findMany({ where: { id: { in: [...ids] } } });
      const userMap = new Map(users.map(u => [u.id, u]));
      // DataLoader requires the batch function to return results in the
      // same order and length as the input keys — mapping over `ids`
      // (not `users`) guarantees that even when some ids miss
      return ids.map(id => userMap.get(id) ?? new Error(`User ${id} not found`));
    }),

    userOrders: new DataLoader<{ userId: string }, Order[]>(
      async (keys) => {
        const userIds = keys.map(k => k.userId);
        const orders = await db.order.findMany({
          where: { userId: { in: userIds } },
          orderBy: { createdAt: "desc" },
        });
        const grouped = new Map<string, Order[]>();
        orders.forEach(o => {
          const list = grouped.get(o.userId) ?? [];
          list.push(o);
          grouped.set(o.userId, list);
        });
        return keys.map(k => grouped.get(k.userId) ?? []);
      },
      { cacheKeyFn: (key) => key.userId } // objects aren't referentially equal by default, so give DataLoader a stable cache key
    ),
  };
}
```

DataLoader is doing two distinct things that are worth naming separately: **batching** (coalescing calls within a tick into one query — the N+1 fix) and **per-request memoization** (calling `.load(id)` twice with the same key returns the cached promise, not a second query). The memoization half means a DataLoader instance must be created fresh per request — sharing one across requests would leak one user's cached data into another's response and never invalidate as the underlying data changes.

## Subscriptions

```typescript
const pubsub = new PubSub();

const resolvers = {
  Subscription: {
    orderStatusChanged: {
      subscribe: (_, { orderId }) => {
        return pubsub.asyncIterableIterator(`ORDER_STATUS_${orderId}`);
      },
    },
  },
  Mutation: {
    updateOrderStatus: async (_, { id, status }, ctx) => {
      const order = await ctx.db.order.update({ where: { id }, data: { status } });
      await pubsub.publish(`ORDER_STATUS_${id}`, { orderStatusChanged: order });
      return { order, errors: [] };
    },
  },
};
```

Filtering the topic to `ORDER_STATUS_${orderId}` rather than publishing every order update to one global topic and filtering client-side is what keeps this a Publish-Subscribe fan-out to only the interested subscribers, instead of broadcasting every event to every connected client. The in-process `PubSub` shown here only works on a single server instance — publish and subscribe both have to happen in the same process's memory. The moment you run more than one GraphQL server instance behind a load balancer, a subscription connected to instance A never hears a mutation published on instance B; you need a broker-backed implementation (Redis, in the same way the websocket-realtime skill uses a Redis adapter for Socket.io) so publish fans out across instances, not just within one.

## Anti-Patterns

- Exposing the database schema directly as the GraphQL schema — couples every client to internal storage decisions
- Resolving nested/list fields without DataLoader — reintroduces the N+1 problem DataLoader exists to solve
- Offset-based pagination on large or frequently-mutated lists — `OFFSET` cost grows with the offset itself, and rows shifting between page requests causes skipped/duplicated items; cursor pagination avoids both
- Throwing raw errors from resolvers instead of returning typed error payloads for expected failure cases
- One monolithic schema file instead of schema split by domain
- No query depth or cost/complexity limit — an unauthenticated or malicious client can request deeply nested or fan-out-heavy queries that are cheap to write but expensive to execute

## Checklist

- [ ] Relay-style cursor pagination for all list fields
- [ ] DataLoader used for every batched entity lookup, created fresh per request
- [ ] Cursor-based DB queries skip the cursor row itself (`skip: 1` in Prisma or equivalent) to avoid duplicating it across pages
- [ ] Mutations return payload types with both a result and an errors field
- [ ] Input types used for mutation arguments
- [ ] Query depth and complexity limits configured
- [ ] Schema split into domain-specific modules
- [ ] Subscriptions use filtered topics, and a broker-backed PubSub implementation if running more than one server instance
