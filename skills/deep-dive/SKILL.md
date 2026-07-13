---
name: deep-dive
description: Claude-native deep research using DAG-based query planning, parallel subagent execution, and gap-driven iteration. No external API needed.
user-invocable: true
argument: The research question or topic to investigate deeply
---

# Deep Dive

Autonomous deep research using the same DAG-based planning pattern as Google's Deep Research — running entirely on Claude Code, no external dependencies.

## How it works

1. **Plan** — decompose the question into a DAG of sub-questions with dependencies
2. **Fan out** — run independent sub-questions in parallel via Agent subagents
3. **Gap analysis** — each subagent returns findings plus identified gaps
4. **Iterate** — significant gaps become new sub-questions, fed back into the DAG
5. **Synthesize** — once all nodes complete, produce a final report

## Why a DAG

The research plan is a dependency graph, not a flat list: some questions are self-contained ("what is X's current market share"), others depend on an answer that doesn't exist yet ("how does that compare to Y" needs both X's and Y's numbers first). Modeling this as a DAG and executing it via **Kahn's-algorithm-style topological layering** — repeatedly launching every node whose dependencies are already satisfied, as one parallel wave — is what makes the fan-out safe: a node never starts before the answers it depends on exist, and independent nodes within the same wave never block each other. Total wall-clock time is the sum of each wave's slowest node, not the sum of every node — the whole point of the DAG over a linear script.

## Steps

### 1. Decompose into a DAG

Given the research question, generate a DAG of sub-questions. Each node has:
- **id**: short identifier (e.g., `q1`, `q2a`)
- **question**: the specific sub-question to research
- **depends_on**: list of node IDs whose answers are needed first (empty = no dependencies)

**Rules for decomposition:**
- Start with foundational/context-setting questions that have no dependencies — these form wave 1
- Build toward analytical/comparative questions that depend on foundational answers
- Aim for 4–8 nodes; cap at 12 even for sprawling topics — beyond that, the synthesis step stops being tractable regardless of how parallel the research was
- Each node should be answerable with 1-3 web searches
- Write each question so a researcher with no other context could answer it standalone — a subagent only sees its own prompt plus whatever dependency findings you paste in, not the rest of the DAG

**Print the DAG** as a table so the first brain can see the plan, then immediately proceed to execution — do not wait for confirmation.

**Create a task for each DAG node** using TaskCreate (description: the sub-question, status: pending). Also create tasks for "Gap analysis" and "Synthesize report." Update each task to `in_progress` when its wave launches and `completed` when the subagent returns — this gives the first brain real-time visibility into progress without polling the DAG state yourself.

```
| ID | Question | Depends on |
|----|----------|------------|
| q1 | ...      | —          |
| q2 | ...      | —          |
| q3 | ...      | q1         |
| q4 | ...      | q1, q2     |
```

### 2. Execute in topological order

**Wave 1** (nodes with no dependencies — the DAG's source nodes): mark all wave-1 tasks `in_progress`, launch every one as a **parallel Agent subagent**, mark each `completed` as it returns. Each subagent gets this prompt:

```
You are a focused researcher. Answer this ONE question using web search:

Question: [the sub-question]

Instructions:
- Use WebSearch to find current, authoritative information
- Use 1-3 searches maximum
- Be specific and cite what you find

Return your answer in this exact format:

## Findings
[Your answer with specific facts, dates, numbers. Cite sources inline.]

## Gaps
[List anything you couldn't fully answer, contradictions you found, or
follow-up questions that would strengthen the answer. If none, say "None."]

## Sources
[List each source as: Title — URL]
```

**Citation persistence:** after each wave completes, append all sources from that wave to a scratch file (e.g. `/tmp/deep-dive-sources-[topic-slug].json`) as `{"node_id", "title", "url"}` objects. This survives context compaction — if subagent results get summarized out of the visible context later, the sources file is still ground truth for the final report's citation list.

**Wave 2+:** once the prior wave completes, a node's dependencies are satisfied the instant every node in its `depends_on` list has returned — mark the newly-eligible tasks `in_progress` and launch them, in parallel with each other, passing the relevant dependency findings into the prompt:

```
You are a focused researcher. Answer this ONE question using web search:

Question: [the sub-question]

Context from prior research:
[Paste findings from dependency nodes]

[same instructions as above]
```

Continue layer by layer until every node has returned — this is exactly Kahn's algorithm run by hand: repeatedly take the nodes with in-degree zero (all dependencies resolved), process them, and let their completion reduce the in-degree of their dependents.

### 3. Gap iteration (max 1 round)

Mark "Gap analysis" `in_progress`. Review the collected gaps across all subagents:
- Minor gaps, or gaps that don't affect the final answer: skip, move to synthesis
- A gap significant enough to change the conclusion: create 1-3 new targeted sub-questions and run them as one final parallel wave

Only one gap-iteration round, ever — this is a bounded refinement step, not a loop that runs until satisfied. Mark "Gap analysis" `completed` whether or not it produced new sub-questions.

### 4. Synthesize

Mark "Synthesize report" `in_progress`. Combine all findings into a final report; mark `completed` once the report file is written. Structure:

```markdown
## Deep Dive: [Topic]

### Executive Summary
[3-5 sentences: the key takeaway]

### Findings

#### [Theme/Section 1]
[Synthesized findings from relevant nodes, not just copy-paste]

#### [Theme/Section 2]
[...]

### Open Questions
[Anything that couldn't be resolved — be honest about what's still unclear]

### Sources
[Deduplicated list of all sources from all subagents]
```

## Rules

- **Always show the DAG plan first**, then start researching immediately — no confirmation needed.
- **Parallel where possible.** Nodes in the same wave should always run as concurrent subagents; serializing them wastes the entire structural benefit of having built a DAG.
- **One gap round max.** Don't spiral into an open-ended research loop.
- **Synthesize, don't concatenate.** The final report reads as one coherent document, not subagent transcripts stapled together.
- **Be honest about confidence.** If the research didn't produce a clear answer, say so — don't fill gaps with speculation.
- **Always persist the final report** to a durable location within the relevant project (e.g. `docs/deep-dive/`, creating it if needed), using a slugified topic + date filename (e.g. `2026-04-02-jira-docs-from-microservices.md`). Never leave the final report only in a scratch/temp path — that's fine for the intermediate sources cache, not for the deliverable.
