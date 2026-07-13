---
name: mcp-development
description: MCP server development including tool design, resource endpoints, prompt templates, and transport configuration
---

# MCP Development

MCP (Model Context Protocol) standardizes how an LLM client talks to a server that exposes tools, data, and prompt templates. The protocol itself is a JSON-RPC exchange over one of two transports (stdio or Streamable HTTP — see Transport below); everything in this file is the SDK sugar on top of that wire format. A well-built MCP server is a **Facade**: it hides a complex subsystem (a database, a filesystem, an internal API) behind a small number of self-describing tools, so the model only ever has to reason about the facade, not the subsystem's real interface.

## MCP Server with Tools

```typescript
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const server = new McpServer({ name: "project-tools", version: "1.0.0" });

server.registerTool(
  "search_files",
  {
    description:
      "Search for files matching a glob pattern in the project directory. Use this before reading a file when you don't know its exact path.",
    inputSchema: {
      pattern: z.string().describe("Glob pattern (e.g., '**/*.ts')"),
      directory: z.string().optional().describe("Base directory to search from"),
    },
  },
  async ({ pattern, directory }) => {
    const files = await glob(pattern, { cwd: directory ?? process.cwd() });
    return {
      content: [
        {
          type: "text",
          text: files.length > 0 ? files.join("\n") : `No files found matching ${pattern}`,
        },
      ],
    };
  }
);

server.registerTool(
  "run_query",
  {
    description:
      "Execute a read-only SQL query against the application database. Use this to answer questions about stored data — never to modify it.",
    inputSchema: {
      query: z.string().describe("SQL SELECT query to execute"),
      limit: z.number().default(100).describe("Maximum rows to return"),
    },
  },
  async ({ query, limit }) => {
    if (!query.trim().toUpperCase().startsWith("SELECT")) {
      return {
        content: [{ type: "text", text: "Only SELECT queries are allowed" }],
        isError: true,
      };
    }
    const rows = await db.query(query, { rowLimit: limit }); // bind the limit, don't string-concat it
    return { content: [{ type: "text", text: JSON.stringify(rows, null, 2) }] };
  }
);
```

`registerTool`/`registerResource`/`registerPrompt` are the current API — the older positional-argument `server.tool(name, description, schema, handler)` / `.resource(...)` / `.prompt(...)` methods still work but are deprecated in favor of the object-based config shown here. Registering a tool corresponds to `tools/list` (the schemas above) and `tools/call` (the handlers) on the wire — the client calls `tools/list` once to learn what's available, then issues `tools/call` per invocation.

## Resources

Resources map to `resources/list` and `resources/read`. Resource metadata (description, MIME type) is a separate config object from the read callback — passing a bare string in that slot either gets ignored or misparsed depending on SDK version, so pass an object:

```typescript
server.registerResource(
  "schema",
  "db://schema",
  { description: "Current database schema with all tables, columns, and relationships", mimeType: "application/json" },
  async (uri) => {
    const schema = await db.query(`
      SELECT table_name, column_name, data_type, is_nullable
      FROM information_schema.columns
      WHERE table_schema = 'public'
      ORDER BY table_name, ordinal_position
    `);
    return {
      contents: [{ uri: uri.href, mimeType: "application/json", text: JSON.stringify(schema, null, 2) }],
    };
  }
);

server.registerResource(
  "config",
  "config://app",
  { description: "Application configuration (secrets redacted)", mimeType: "application/json" },
  async (uri) => {
    const safe = redactSecrets(await loadConfig());
    return {
      contents: [{ uri: uri.href, mimeType: "application/json", text: JSON.stringify(safe, null, 2) }],
    };
  }
);
```

Resources are read-only by protocol convention — if the operation mutates state, it belongs in `tools`, not `resources`, regardless of how convenient the URI addressing looks.

## Prompt Templates

Prompts map to `prompts/list` and `prompts/get` — they return a structured starting message set for the *client* to send, not something the server executes itself:

```typescript
server.registerPrompt(
  "review-code",
  {
    description: "Review code changes for bugs, security issues, and style",
    argsSchema: {
      diff: z.string().describe("Git diff or code to review"),
      focus: z.enum(["security", "performance", "style", "all"]).default("all"),
    },
  },
  async ({ diff, focus }) => ({
    messages: [
      { role: "user", content: { type: "text", text: `Review this code diff. Focus: ${focus}\n\n${diff}` } },
    ],
  })
);
```

## Transport

MCP defines two standard transports, and the choice is a real client/server boundary decision, not just wiring:

- **stdio** — the server is a child process the client spawns and talks to over stdin/stdout. Zero network exposure, simplest to reason about, but only works when client and server share a machine (or the client can spawn a process, e.g. via SSH). This is the default for local dev tools and editor integrations.
- **Streamable HTTP** — a single HTTP endpoint that accepts POSTed JSON-RPC requests and can upgrade individual responses to a Server-Sent Events stream when the server needs to push multiple messages back. This is the current spec's remote transport; it replaced an earlier two-endpoint HTTP+SSE design, so don't wire up a separate `/sse` endpoint from scratch — one endpoint handles both request/response and streaming. Use this when the server needs to run on infrastructure the client doesn't control, at the cost of needing real authentication (bearer tokens, OAuth) since the endpoint is now network-reachable.

```typescript
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

const transport = new StdioServerTransport();
await server.connect(transport);
```

For Streamable HTTP, connect an `StreamableHTTPServerTransport` to your HTTP framework's route instead — the SDK handles the request/response vs. SSE-upgrade decision per message.

## Client Configuration

```json
{
  "mcpServers": {
    "project-tools": {
      "command": "node",
      "args": ["./mcp-server/dist/index.js"],
      "env": { "DATABASE_URL": "postgres://localhost:5432/app" }
    },
    "remote-server": {
      "url": "https://mcp.example.com/mcp",
      "headers": { "Authorization": "Bearer ${MCP_TOKEN}" }
    }
  }
}
```

The first entry is stdio (client owns the process lifecycle); the second is Streamable HTTP (client just needs a URL and credentials).

## Anti-Patterns

- Creating tools with vague descriptions that don't explain when to use them
- Not validating inputs with Zod schemas before processing
- Returning raw error stack traces to the client
- Missing `isError: true` on error responses
- Modeling a mutating operation as a `resource` because the URI addressing is convenient
- Creating too many fine-grained tools instead of composable ones
- Not redacting secrets in resource responses
- String-interpolating user-controlled values into SQL instead of binding parameters

## Checklist

- [ ] Each tool has a description explaining when and why to use it, not just what it does
- [ ] Input parameters validated with Zod schemas and descriptive messages
- [ ] Error responses set `isError: true` with a user-friendly (not stack-trace) message
- [ ] Resources expose read-only data only, with secrets redacted
- [ ] Prompt templates provide structured starting points for common tasks
- [ ] Server handles graceful shutdown on SIGINT/SIGTERM
- [ ] Tools are composable (do one thing well) rather than monolithic
- [ ] Transport choice (stdio vs. Streamable HTTP) matches the actual deployment — remote servers authenticate
