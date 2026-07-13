---
name: llm-integration
description: LLM integration patterns including API usage, streaming, function calling, RAG pipelines, and cost optimization
---

# LLM Integration

## API Client Pattern

Wrap the raw SDK behind a small function so callers never see request/response shapes directly — a thin **Facade** over the SDK. Callers get a stable two-argument function; if you later add retries, logging, or swap providers, nothing outside this module changes.

```typescript
import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic(); // reads ANTHROPIC_API_KEY from the environment

async function generateResponse(
  systemPrompt: string,
  userMessage: string,
  options?: { maxTokens?: number }
): Promise<string> {
  const response = await client.messages.create({
    model: "claude-sonnet-5",
    max_tokens: options?.maxTokens ?? 1024,
    system: systemPrompt,
    messages: [{ role: "user", content: userMessage }],
  });

  const textBlock = response.content.find((block) => block.type === "text");
  return textBlock?.text ?? "";
}
```

Note there's no `temperature` knob here — steer output through the prompt and (for reasoning-heavy tasks) an effort/thinking setting rather than sampling parameters; on current-generation models several sampling parameters are rejected outright if set to a non-default value. The SDK already retries connection errors, 408, 409, 429, and 5xx with exponential backoff (default 2 retries) — don't hand-roll that unless you need different limits.

## Streaming Responses

Stream anything user-facing: it cuts perceived latency to first token and sidesteps the request-timeout ceiling that large `max_tokens` values run into on non-streaming calls.

```typescript
async function streamResponse(
  messages: Anthropic.MessageParam[],
  onChunk: (text: string) => void
): Promise<string> {
  const stream = client.messages.stream({
    model: "claude-sonnet-5",
    max_tokens: 4096,
    messages,
  });

  let fullText = "";
  for await (const event of stream) {
    if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
      onChunk(event.delta.text);
      fullText += event.delta.text;
    }
  }
  return fullText;
}
```

`stream.finalMessage()` (or the Python `stream.get_final_message()`) gives you the fully-accumulated `Message` — including `usage` and `stop_reason` — without hand-rolling accumulation logic.

## Function Calling (Tool Use)

A model response can contain **more than one** `tool_use` block in the same turn (parallel tool calls are on by default) — a loop that only inspects the first one silently drops the rest, and the follow-up request will be malformed because some `tool_use` blocks never got a matching `tool_result`. Handle every block, and return every result in a single `user` message:

```typescript
const tools: Anthropic.Tool[] = [
  {
    name: "search_database",
    description: "Search the product database by name, category, or price range. Call this whenever the user asks about product availability or pricing.",
    input_schema: {
      type: "object",
      properties: {
        query: { type: "string", description: "Search query" },
        category: { type: "string", description: "Product category filter" },
        max_price: { type: "number", description: "Maximum price" },
      },
      required: ["query"],
    },
  },
];

async function agentLoop(userMessage: string): Promise<string> {
  const messages: Anthropic.MessageParam[] = [{ role: "user", content: userMessage }];

  while (true) {
    const response = await client.messages.create({
      model: "claude-sonnet-5",
      max_tokens: 4096,
      tools,
      messages,
    });

    messages.push({ role: "assistant", content: response.content });

    if (response.stop_reason !== "tool_use") {
      const text = response.content.find((b) => b.type === "text");
      return text?.type === "text" ? text.text : "";
    }

    // Execute EVERY tool_use block from this turn, not just the first.
    const toolResults: Anthropic.ToolResultBlockParam[] = [];
    for (const block of response.content) {
      if (block.type !== "tool_use") continue;
      const result = await executeToolCall(block.name, block.input);
      toolResults.push({ type: "tool_result", tool_use_id: block.id, content: result });
    }

    messages.push({ role: "user", content: toolResults });
  }
}
```

Two request-response contract details this depends on: (1) the assistant turn you append to history must be the *complete* `response.content` array — dropping the `tool_use` blocks breaks the pairing the API expects on the next turn; (2) all `tool_result` blocks for one turn belong in one `user` message, not one message per result — the API requires `user`/`assistant` turns to strictly alternate, so two consecutive `user` messages (one `tool_result` each) is a malformed request, not just a stylistic choice.

## RAG Pipeline

```typescript
async function retrieveAndGenerate(query: string): Promise<string> {
  const queryEmbedding = await embed(query);

  // Vector search cost depends on the index: brute-force cosine similarity is
  // O(n) in the corpus size; an ANN index (HNSW, IVF) trades a small recall
  // loss for roughly O(log n) lookups. Below a few hundred thousand vectors,
  // brute force is often fast enough that the index complexity doesn't matter —
  // measure before adding index infrastructure.
  const relevantChunks = await vectorDb.search({
    vector: queryEmbedding,
    topK: 5,
    filter: { source: "documentation" },
  });

  const context = relevantChunks.map((chunk, i) => `[${i + 1}] ${chunk.text}`).join("\n\n");

  const response = await client.messages.create({
    model: "claude-sonnet-5",
    max_tokens: 2048,
    system:
      "Answer questions using the provided context. Cite sources with [n] notation. If the context doesn't contain the answer, say so.",
    messages: [{ role: "user", content: `Context:\n${context}\n\nQuestion: ${query}` }],
  });

  const block = response.content[0];
  return block.type === "text" ? block.text : "";
}
```

Retrieval quality is the bottleneck for RAG output quality, not prompt wording — evaluate retrieval (precision/recall of the top-k chunks against a labeled query set) before tuning the generation prompt.

## Document Chunking

A single O(n) pass over the sentence-split text, greedily packing sentences into a chunk until the size budget is hit, then starting the next chunk with a trailing slice of the previous one for continuity:

```typescript
function chunkDocument(text: string, options: { chunkSize: number; overlapChars: number }): string[] {
  const { chunkSize, overlapChars } = options;
  const sentences = text.split(/(?<=[.!?])\s+/);
  const chunks: string[] = [];
  let current = "";

  for (const sentence of sentences) {
    if (current.length + sentence.length > chunkSize && current.length > 0) {
      chunks.push(current.trim());
      // Carry the tail of the current chunk forward so the next chunk isn't
      // missing context right at its start. This is a character-count
      // approximation, not sentence-aware — good enough for retrieval, not
      // for anything that needs exact token boundaries (use count_tokens for that).
      current = current.slice(-overlapChars) + " " + sentence;
    } else {
      current += (current ? " " : "") + sentence;
    }
  }
  if (current.trim()) chunks.push(current.trim());
  return chunks;
}
```

## Cost and Model Selection

Model choice is a latency/cost/quality tradeoff, not a one-size decision — classify by task first:

```typescript
function selectModel(task: TaskType): string {
  switch (task) {
    case "classification":
    case "extraction":
      return "claude-haiku-4-5"; // cheapest, fastest — fine for narrow, well-specified tasks
    case "analysis":
    case "coding":
      return "claude-sonnet-5"; // best cost/quality balance for most production workloads
    case "complex-reasoning":
      return "claude-opus-4-8"; // reserve for the hardest, highest-value calls
    default:
      return "claude-sonnet-5";
  }
}
```

Two more cost levers worth more than model choice alone: **prompt caching** (a stable system prompt or shared context, marked with `cache_control`, is billed at roughly 0.1x on a cache read vs. full price — but a cache write costs ~1.25x, so it only pays off across repeated requests within the cache TTL) and **batching** (the Batches API runs at roughly half price when a response isn't needed within seconds).

## Anti-Patterns

- Sending entire documents when only relevant chunks are needed
- Relying on custom retry logic instead of the SDK's built-in exponential backoff
- Ignoring `usage` fields (leads to unexpected costs and no signal when caching stops working)
- Using the most expensive model for simple classification tasks
- Not validating or sanitizing LLM output before using it in code or SQL
- Building RAG without evaluating retrieval quality first
- Only reading the first `tool_use` block when a turn can contain several

## Checklist

- [ ] API calls rely on SDK retry/backoff rather than custom retry loops
- [ ] Streaming used for user-facing responses and for any `max_tokens` large enough to risk a timeout
- [ ] Tool-use loop handles every `tool_use` block in a turn and returns all results in one message
- [ ] Function calling schemas include descriptions that say *when*, not just what
- [ ] RAG chunks sized appropriately (roughly 500–1000 tokens) with overlap, and retrieval quality evaluated separately from generation
- [ ] Model selection based on task complexity, not chosen by default
- [ ] `usage.cache_read_input_tokens` checked to confirm caching is actually hitting
- [ ] LLM output validated before downstream use
