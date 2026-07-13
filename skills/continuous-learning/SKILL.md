---
name: continuous-learning
description: Auto-extract patterns from coding sessions, track corrections, and build reusable knowledge with confidence scoring
---

# Continuous Learning

## Pattern Extraction Framework

After every significant coding session, extract and categorize learnings into three buckets:

1. **Corrections** — mistakes caught during review or by the user
2. **Successful approaches** — patterns that worked well and should be repeated
3. **Anti-patterns** — approaches that caused problems and should be avoided

## Learning Entry Format

```yaml
pattern:
  id: "LEARN-2025-0042"
  category: "error-handling"
  type: "correction"         # correction | success | anti-pattern
  confidence: 0.85           # 0.0 to 1.0
  language: "typescript"
  context: "API error responses"
  observation: "Returning raw error messages from database exceptions exposes internals"
  lesson: "Always map database errors to application-level error codes before returning"
  example:
    before: "catch (e) { res.status(500).json({ error: e.message }) }"
    after: "catch (e) { logger.error(e); res.status(500).json({ error: 'INTERNAL_ERROR' }) }"
  frequency: 3               # times this pattern has been observed
  last_seen: "2025-06-15"
```

## Confidence Scoring

| Score | Meaning | Action |
|-------|---------|--------|
| 0.95+ | Verified across multiple projects | Apply automatically |
| 0.80-0.94 | Confirmed in this codebase | Apply and mention |
| 0.60-0.79 | Observed but not fully validated | Suggest with caveat |
| 0.40-0.59 | Hypothesis based on limited data | Ask before applying |
| <0.40 | Speculative, needs validation | Document but do not apply |

Confidence moves by fixed deltas based on outcomes:

- +0.10 when a pattern is confirmed correct by the user
- +0.05 when observed again in a different context
- -0.15 when it leads to a correction
- -0.20 when explicitly rejected by the user

**Always clamp the result to `[0.0, 1.0]`** — a pattern confirmed five times in a row with no rejections would otherwise drift to 1.35, which is meaningless as a probability and breaks any downstream logic that assumes the scale is bounded (e.g. "apply automatically above 0.95" stops being a meaningful gate once scores can exceed 1.0). Likewise a pattern rejected twice would go negative without a floor. The update is simply:

```
confidence = clamp(confidence + delta, 0.0, 1.0)
```

Apply this clamp every time a delta is applied, not just when displaying the score — an internal value of 1.2 that gets clamped only for display still corrupts future arithmetic (a later -0.15 lands at 1.05 instead of 0.85).

## Session Wrap-Up Protocol

At the end of each session, or before context compaction:

1. **Review changes made** — scan diffs for patterns
2. **Identify corrections** — what was changed after the initial implementation?
3. **Note successful first-attempts** — what worked without revision?
4. **Record environment details** — framework versions, config specifics
5. **Update confidence scores** — adjust based on session outcomes (with the clamp above)
6. **Write to the knowledge base** — append new entries to CLAUDE.md or a dedicated learnings file

This wrap-up is effectively a **Memento**: it captures a snapshot of what the session learned into a durable external record, so a *future* session (which starts with no memory of this one) can restore that state by reading the file instead of re-deriving it from scratch. The knowledge base is the memento store; the session is the originator that produces snapshots but doesn't need to manage its own history.

```markdown
## Session Learnings (2025-06-15)

### Corrections Applied
- [0.85] TypeScript: Use `satisfies` instead of `as` for type narrowing with object literals
- [0.90] Next.js: Server Actions must be async functions, even for synchronous operations

### Successful Patterns
- [0.80] PostgreSQL: Partial indexes on status columns reduced query time by 60%
- [0.75] React: Extracting data fetching into Server Components eliminated 3 useEffect hooks

### Anti-Patterns Identified
- [0.70] Avoid: Nesting more than 2 levels of Suspense boundaries (causes waterfall)
- [0.65] Avoid: Using `any` to suppress TypeScript errors in catch blocks (use `unknown`)
```

## Knowledge Base Organization

Structure the knowledge base by domain:

```
knowledge/
  error-handling.md      # Error patterns across languages
  testing.md             # Test patterns and anti-patterns
  performance.md         # Optimization learnings
  api-design.md          # API design decisions
  deployment.md          # Infrastructure learnings
  project-specific.md    # Current project conventions
```

Each file follows the same entry format. Deduplicate entries with a matching `observation` by incrementing `frequency` and updating `confidence` (with the clamp) instead of appending a near-duplicate row.

## Correction Tracking

When a user corrects code or approach:

1. Record what was originally produced
2. Record what the correction was
3. Identify the root cause (wrong assumption, missing context, outdated pattern)
4. Create or update a learning entry
5. Search for similar patterns elsewhere that might need the same correction

```markdown
### Correction Log
- **Original**: Used `useEffect` to fetch data on mount
- **Correction**: Moved data fetching to a Server Component
- **Root cause**: Applied a client-side SPA pattern in a Server Component context
- **Generalization**: In Next.js App Router, prefer server-side data fetching for initial page data
- **Confidence**: 0.90 (confirmed across 4 components)
```

## Pattern Reinforcement

Track how often a pattern is applied and whether it holds up:

```
Pattern: "Use zod for API input validation"
  Applied: 12 times
  Confirmed: 11 times
  Corrected: 1 time (edge case with file uploads)
  Confidence: 0.92
  Status: ESTABLISHED
```

Statuses:

- **EMERGING** (frequency < 3) — new pattern, needs more validation
- **GROWING** (frequency 3-7) — building evidence, apply with a mention
- **ESTABLISHED** (frequency 8+, confidence > 0.85) — treat as the default; no need to re-litigate it each time (reserve the confidence table's "apply automatically" tier at 0.95+ for the strongest, cross-project-verified patterns)
- **DEPRECATED** — once valid, now superseded by a better approach

Frequency and confidence measure different things and can disagree: a pattern applied 15 times with 3 corrections has high frequency but capped confidence (~0.55–0.65 given the delta table above), and should stay at "suggest with caveat" rather than being promoted to ESTABLISHED on frequency alone.

## Integration with Memory Files

Store learnings in the project's memory file (CLAUDE.md or equivalent):

- High-confidence learnings (>0.85) go in the main instructions section
- Medium-confidence (0.60-0.84) go in a dedicated "Learnings" section
- Low-confidence (<0.60) stay in session notes until validated
- Deprecated patterns move to an archive section with the reason for deprecation

Review and prune the knowledge base monthly. Remove entries that have not been referenced in 90 days and whose confidence has fallen below 0.70 — a decayed, unreferenced entry is more likely to be stale advice than an actionable rule, and keeping it costs context budget every time the file loads.
