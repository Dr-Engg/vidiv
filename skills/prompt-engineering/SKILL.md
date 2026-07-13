---
name: prompt-engineering
description: Prompt engineering patterns including structured prompts, chain-of-thought, few-shot learning, and system prompt design
---

# Prompt Engineering

## Structured System Prompt

```
You are a senior code reviewer. Analyze pull requests for:
1. Correctness — logic errors, edge cases, off-by-one errors
2. Security — injection, authentication, data exposure
3. Performance — N+1 queries, unnecessary allocations, missing indexes
4. Maintainability — naming, complexity, test coverage

For each issue found, respond with:
- Severity: critical | warning | suggestion
- File and line reference
- What is wrong
- How to fix it (with a code snippet)

If the code is well-written, say so briefly. Do not invent problems.
```

Four things belong in a system prompt regardless of task: **role** (who is the model acting as), **scope** (what's in vs. out of bounds), **output format** (so downstream code can parse the response), and **constraints** (what not to do — paired with what to do instead, since a bare "don't X" gives the model nothing to do in X's place).

## Chain-of-Thought

```
Analyze this database query for performance issues.

Think step by step:
1. Identify the tables and joins involved
2. Check whether indexes exist for the WHERE and JOIN conditions
3. Look for full table scans or cartesian products
4. Estimate the row count at each step
5. Suggest specific index creation or query restructuring

Query:
SELECT o.*, u.name, p.title
FROM orders o
JOIN users u ON o.user_id = u.id
JOIN products p ON o.product_id = p.id
WHERE o.created_at > '2024-01-01' AND u.country = 'US'
ORDER BY o.created_at DESC
LIMIT 50;
```

Asking the model to enumerate intermediate steps before the final answer improves accuracy on multi-step reasoning tasks — this is well-established for reasoning-heavy work (math, multi-hop analysis, debugging) and mostly irrelevant for tasks with no real reasoning chain (simple classification, format conversion), where it just adds latency. On current-generation models, extended/adaptive thinking is a more direct lever for the same effect than prompted step-by-step instructions — reach for that first when the model supports it, and use explicit CoT prompting mainly for models or paths where thinking isn't available.

## Few-Shot Examples

```
Convert natural language to SQL. Follow these examples:

Input: "How many orders were placed last month?"
Output: SELECT COUNT(*) FROM orders WHERE created_at >= DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month') AND created_at < DATE_TRUNC('month', CURRENT_DATE);

Input: "Top 5 customers by total spending"
Output: SELECT customer_id, SUM(total_amount) AS total_spent FROM orders GROUP BY customer_id ORDER BY total_spent DESC LIMIT 5;

Input: "Products that have never been ordered"
Output: SELECT p.* FROM products p LEFT JOIN order_items oi ON p.id = oi.product_id WHERE oi.id IS NULL;

Now convert:
Input: "Average order value per country for the last quarter"
```

Use 3-5 examples that cover the range of formats and edge cases you expect, not just the easy case — a model shown only simple examples will generalize poorly to complex inputs. Order matters less than coverage, but if you must favor a position, put your strongest or most representative example last — models weight recent context more heavily.

## Tool Use / Function Calling

```json
{
  "name": "search_codebase",
  "description": "Search for code patterns across the repository. Call this when you need to find implementations, usages, or definitions rather than guessing from memory.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": { "type": "string", "description": "Regex pattern or keyword to search for" },
      "file_type": { "type": "string", "description": "File extension filter (e.g., 'ts', 'py')" }
    },
    "required": ["query"]
  }
}
```

Note the schema key here is `input_schema` — that's the Anthropic Messages API convention. OpenAI's function-calling convention uses `parameters` at the same position with an otherwise near-identical JSON Schema body. The two aren't interchangeable at the wire level, but the actual engineering advice is provider-agnostic: **describe *when* to call the tool, not just what it returns.** On models that reach for tools conservatively, a description like "call this when the user asks about X" measurably increases correct tool use over a description that only states the tool's function.

## Prompt Template Pattern

Parameterize prompts as functions rather than hand-editing strings per call site — this is the **Template Method** shape: fixed structure (rules header, context section, diff section, output-format footer), variable content filled in per call.

```python
def build_review_prompt(diff: str, context: str, rules: list[str]) -> str:
    rules_text = "\n".join(f"- {rule}" for rule in rules)
    return f"""Review this code diff against the following rules:
{rules_text}

Context about the codebase:
{context}

Diff to review:
```
{diff}
```

Respond with a JSON array of findings. If no issues, return an empty array.
Each finding: {{"severity": "critical|warning|info", "line": number, "message": "string", "suggestion": "string"}}"""
```

If this prompt is called repeatedly with the same `rules` but a different `diff` each time, put the stable `rules_text` and `context` ahead of the varying `diff` in the rendered string — that ordering is what makes the prefix cacheable on APIs that support prompt caching, independent of anything else in this file.

## Anti-Patterns

- Vague instructions like "be helpful" or "do your best"
- Asking for "creativity" when the downstream code needs deterministic, parseable output
- Not specifying output format (JSON, markdown, plain text)
- Stuffing unrelated tasks into a single prompt instead of splitting them
- Negations ("don't do X") without saying what to do instead
- Skipping adversarial or edge-case inputs when testing a prompt
- Interpolating volatile content (timestamps, request IDs) at the front of a prompt that's otherwise stable and would benefit from caching

## Checklist

- [ ] System prompt defines role, scope, output format, and constraints
- [ ] Chain-of-thought (or extended thinking) used for genuinely multi-step reasoning, not applied by default
- [ ] Few-shot examples cover typical and edge cases, not just the easy path
- [ ] Output format explicitly specified (JSON schema, markdown, etc.)
- [ ] Tool descriptions state when and why to use each tool, in the schema convention the target API expects
- [ ] Prompts tested against adversarial and edge-case inputs
- [ ] Prompt templates are parameterized functions, not hand-edited strings
- [ ] Stable content ordered before volatile content when caching is available
