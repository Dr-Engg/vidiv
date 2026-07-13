---
name: websocket-realtime
description: Real-time communication patterns with WebSocket, Socket.io, Server-Sent Events, and scaling strategies
---

# WebSocket & Real-Time

## WebSocket Server

```typescript
import { WebSocketServer, WebSocket } from "ws";

const wss = new WebSocketServer({ port: 8080 });

const rooms = new Map<string, Set<WebSocket>>();

wss.on("connection", (ws, req) => {
  // authenticate during the handshake, not after — an unauthenticated
  // socket that's allowed to send messages first is an open door
  const userId = authenticateFromUrl(req.url);
  if (!userId) {
    ws.close(4001, "Unauthorized"); // app-specific close codes live in 4000-4999
    return;
  }

  ws.on("message", (data) => {
    const message = JSON.parse(data.toString());
    switch (message.type) {
      case "join":
        joinRoom(message.room, ws);
        break;
      case "leave":
        leaveRoom(message.room, ws);
        break;
      case "broadcast":
        broadcastToRoom(message.room, message.payload, ws);
        break;
    }
  });

  ws.on("close", () => {
    rooms.forEach((members) => members.delete(ws));
  });

  ws.send(JSON.stringify({ type: "connected", userId }));
});

function joinRoom(room: string, ws: WebSocket) {
  if (!rooms.has(room)) rooms.set(room, new Set());
  rooms.get(room)!.add(ws);
}

function leaveRoom(room: string, ws: WebSocket) {
  rooms.get(room)?.delete(ws);
}

function broadcastToRoom(room: string, payload: unknown, sender: WebSocket) {
  const members = rooms.get(room);
  if (!members) return;
  const message = JSON.stringify({ type: "message", room, payload });
  members.forEach((client) => {
    if (client === sender || client.readyState !== WebSocket.OPEN) return;

    // Backpressure: if a client's TCP receive window is full (slow network,
    // slow consumer), ws buffers unsent bytes in memory rather than blocking.
    // Left unchecked, one stalled client can accumulate unbounded memory as
    // every broadcast keeps queuing more data behind what it hasn't read yet.
    if (client.bufferedAmount > 1_000_000) {
      client.close(4008, "Buffer full — client too slow");
      return;
    }
    client.send(message);
  });
}
```

This in-process `Map` of rooms only works for a single server instance — it has no visibility into connections held by other instances, which is why horizontally-scaled deployments need the Redis-backed fan-out shown below.

## Socket.io with a Redis Adapter (Publish-Subscribe Across Instances)

```typescript
import { Server } from "socket.io";
import { createAdapter } from "@socket.io/redis-adapter";
import { createClient } from "redis";

const io = new Server(httpServer, {
  cors: { origin: "https://app.example.com" },
  pingTimeout: 20000,   // how long to wait for a pong before considering the connection dead
  pingInterval: 25000,  // how often to probe
});

const pubClient = createClient({ url: "redis://localhost:6379" });
const subClient = pubClient.duplicate(); // a connection in subscribe mode can't run normal commands, hence a dedicated duplicate
await Promise.all([pubClient.connect(), subClient.connect()]);
io.adapter(createAdapter(pubClient, subClient));

io.use(async (socket, next) => {
  const token = socket.handshake.auth.token;
  try {
    socket.data.user = verifyToken(token);
    next();
  } catch {
    next(new Error("Authentication failed"));
  }
});

io.on("connection", (socket) => {
  socket.join(`user:${socket.data.user.id}`);

  socket.on("chat:join", (roomId) => {
    socket.join(`chat:${roomId}`);
    socket.to(`chat:${roomId}`).emit("chat:userJoined", socket.data.user);
  });

  socket.on("chat:message", async ({ roomId, text }) => {
    const message = await saveMessage(roomId, socket.data.user.id, text);
    io.to(`chat:${roomId}`).emit("chat:message", message);
  });

  socket.on("disconnect", () => {
    console.log(`User ${socket.data.user.id} disconnected`);
  });
});
```

The Redis adapter turns Socket.io's `io.to(room).emit(...)` into a genuine Publish-Subscribe fan-out: instead of only reaching sockets held in this process's memory, the emit is published to a Redis channel that every server instance subscribes to, so a message from a socket connected to instance A reaches a socket connected to instance B. Like plain Redis Pub/Sub, this is at-most-once and non-durable — a server instance that's down at publish time simply misses it, which is acceptable for chat/presence broadcast but wrong for anything that must be replayed on reconnect (use a persisted message store queried on join for that, as `chat:message` does via `saveMessage`).

## Server-Sent Events (SSE)

```typescript
app.get("/events/:userId", authenticate, async (req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache",
    Connection: "keep-alive",
  });

  const sendEvent = (event: string, data: unknown) => {
    res.write(`event: ${event}\n`);
    res.write(`data: ${JSON.stringify(data)}\n\n`);
  };
  sendEvent("connected", { userId: req.params.userId });

  const heartbeat = setInterval(() => {
    res.write(":heartbeat\n\n"); // comment line — keeps proxies/load balancers from timing out the idle connection
  }, 30000);

  // Each SSE connection gets its own Redis subscriber connection. Calling
  // SUBSCRIBE on a shared client puts *that entire client* into subscriber
  // mode, breaking any other command traffic on it and making per-connection
  // subscribe/unsubscribe collide across unrelated requests — the same
  // reason the Socket.io adapter above uses a dedicated duplicate() client.
  const subscriber = redis.duplicate();
  await subscriber.connect();

  const onMessage = (message: string) => {
    const event = JSON.parse(message);
    sendEvent(event.type, event.data);
  };
  await subscriber.subscribe(`user:${req.params.userId}`, onMessage);

  req.on("close", () => {
    clearInterval(heartbeat);
    subscriber.unsubscribe().finally(() => subscriber.quit());
  });
});
```

SSE is simpler than WebSocket for server-to-client-only streaming: it rides plain HTTP, so it passes through proxies and load balancers that don't understand the `Upgrade` handshake, and the browser's `EventSource` reconnects automatically on drop. Its limitation is exactly that one-directionality — anything needing client-to-server messages on the same channel (chat input, control commands) needs a second HTTP request or a real WebSocket.

## Client Reconnection

```typescript
class ReconnectingWebSocket {
  private ws: WebSocket | null = null;
  private retryCount = 0;
  private maxRetries = 10;

  constructor(private url: string) {
    this.connect();
  }

  private connect() {
    this.ws = new WebSocket(this.url);
    this.ws.onopen = () => { this.retryCount = 0; };
    this.ws.onclose = () => { this.scheduleReconnect(); };
    this.ws.onerror = () => { this.ws?.close(); }; // triggers onclose, single reconnect path instead of two
  }

  private scheduleReconnect() {
    if (this.retryCount >= this.maxRetries) return;
    // exponential backoff capped at 30s: 1s, 2s, 4s, 8s, 16s, 30s, 30s...
    const delay = Math.min(1000 * 2 ** this.retryCount, 30000);
    this.retryCount++;
    setTimeout(() => this.connect(), delay);
  }

  send(data: string) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(data);
    }
  }
}
```

Uncapped linear retry (reconnect every second forever) is what turns one server restart into a thundering herd of every client reconnecting in the same instant; exponential backoff spreads that out, and a cap (here 30s) keeps the wait from growing unbounded. Add random jitter to the delay in production — without it, clients that all connected around the same time (e.g., right after a deploy) stay synchronized in their retry timing indefinitely.

## Anti-Patterns

- Authenticating after the connection is already accepting messages instead of during the handshake
- No message size limit — an unbounded payload from one client can exhaust server memory or block the event loop while parsing
- No heartbeat/ping-pong — a half-closed TCP connection (client vanished without a clean close) can sit in the room/connection map forever, silently "sending" to a socket nobody's reading
- Choosing WebSocket for a purely server-to-client feed where SSE would be simpler and traverse infrastructure more easily
- Skipping the Redis (or equivalent) adapter for Socket.io when running more than one server instance — broadcasts silently only reach sockets on the same process
- Synchronous, CPU-heavy processing of an incoming message on the event loop, stalling every other connection on that process for its duration
- Sending into a slow client without checking `bufferedAmount`, letting one stalled consumer grow server memory unbounded

## Checklist

- [ ] WebSocket connections authenticated during the handshake, before any message is processed
- [ ] Message size limits enforced on incoming data
- [ ] Heartbeat mechanism detects and closes stale/half-open connections
- [ ] Client implements exponential backoff (with jitter) for reconnection
- [ ] Redis (or equivalent broker) adapter used for multi-server deployment, understood as best-effort delivery, not durable
- [ ] SSE used when communication is server-to-client only
- [ ] Each SSE/pub-sub subscription uses a dedicated Redis client, not one shared across concurrent requests
- [ ] Room/channel membership cleaned up on disconnect
- [ ] Outgoing sends check `bufferedAmount` (or the platform equivalent) to bound memory against slow consumers
- [ ] Rate limiting applied to inbound messages to prevent flooding
