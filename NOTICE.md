# Notice & Attribution

This repo combines and adapts content from three upstream projects. This
file records where each part came from and under what license, so
provenance isn't lost as the repo evolves.

## 1. `awesome-claude-code-subagents` (VoltAgent) — MIT

https://github.com/VoltAgent/awesome-claude-code-subagents

Source of the canonical version of every agent whose name overlapped
between VoltAgent's and the toolkit's agent sets (154 files), and the
structural basis for `tools/catalog/` (adapted from their
`tools/subagent-catalog/` — reworked for local-first search across
agents/commands/skills instead of a remote-fetch cache, since this repo
bundles the files directly).

## 2. `awesome-claude-code-toolkit` (rohitg00) — Apache-2.0

https://github.com/rohitg00/awesome-claude-code-toolkit

Source of: `commands/` (42 files), `skills/` (40 folders), `hooks/`
(including `hooks/scripts/smart-approve.py`, itself originally credited
there to Yair Liberzon — that attribution is preserved in the file),
`rules/` (15 files), `templates/`, `mcp-configs/` (16 bundles),
`contexts/`, `examples/`, and the 56 agents whose names had no VoltAgent
counterpart. Not carried over: the toolkit's 120 thin per-item plugin
wrappers (replaced here with ~14 consolidated plugins) and its README's
large external link tables (companion apps / ecosystem / related lists —
these had accumulated low-scrutiny, spam-prone entries and mixed
duplicated content across sections).

## 3. `awesome-claude-code` (hesreallyhim) — CC BY-NC-ND 4.0

https://github.com/hesreallyhim/awesome-claude-code

**No content or code from this repo is included here.** Its license
(NoDerivatives, NonCommercial) doesn't permit reuse in a repo like this
one. It's credited here only as *architectural inspiration*: the idea of
treating README tables as generated output from a single source of truth
(rather than hand-maintained prose) — reimplemented from scratch in
`scripts/generate_readme.py`, which shares no code with the original.

## Agent dedup rule

80 agent names existed in both VoltAgent's and the toolkit's sets, with
substantively different content per file (not literal duplicates — two
different takes on the same role). This repo keeps VoltAgent's version as
canonical for all 80 and adds the toolkit's other 56 uniquely-named
agents unchanged, rather than cherry-picking per file. See the root
README and `agents/<category>/README.md` files for the resulting list;
if you'd prefer the toolkit's take on any specific overlapping role, it
can still be found in the original `awesome-claude-code-toolkit` repo.

## Post-merge content cleanup (2026-07)

A quality audit after the initial merge found and fixed several issues in
the merged content itself (not just the merge/dedup tooling):

- **Fabricated metrics removed.** 130 of the original 210 agents (mostly
  from the toolkit's VoltAgent-overlap set) ended their body with a
  scripted "delivery/completion" line stating invented, hyper-specific
  fake statistics (e.g. "reduced costs by 35%", "managing 2.3M contexts
  with 47ms average retrieval time") as if they were real results. These
  lines were deleted; nothing else in the affected files changed.
- **10 additional near-duplicate agents consolidated.** The original
  same-name dedup rule (above) didn't catch pairs with *different* names
  covering the same role, since VoltAgent and the toolkit sometimes named
  the same specialization differently. Removed the generic/checklist
  version and kept the more substantive one in each case: kept
  `vue-specialist`, `typescript-specialist`, `golang-developer`,
  `php-developer`, `swift-developer`, `python-engineer`,
  `database-admin`, `accessibility-specialist`, `workflow-director`, and
  `customer-success`; removed their weaker counterparts
  (`vue-expert`, `typescript-pro`, `golang-pro`, `php-pro`,
  `swift-expert`, `python-pro`, `database-administrator`,
  `accessibility-tester`, `workflow-orchestrator`,
  `customer-success-manager`). `machine-learning-engineer` and
  `ml-engineer` were reviewed and kept as-is: both share the same
  generic writing style, but cover genuinely different scope (serving
  infrastructure vs. training/lifecycle), so neither is a clean removal.
- **`skills/agentkit-seo` removed.** It dispatched to six module skills
  (`agentkit-seo-linkedin`, `-github`, `-cv-ats`, `-web-portfolio`,
  `-x-twitter`, `-agent-context-optimization`) that never existed
  anywhere in this repo — a non-functional router with no destinations.
- **`skills/styleseed` corrected.** Its Quick Start told the user to
  `cp -r styleseed/engine/*`, but no `engine/` directory ships in this
  repo — that command only works after separately cloning the external
  `bitjaru/styleseed` project, which the doc didn't say. Fixed the
  instructions and dropped hardcoded rule/component/command counts that
  had already drifted from the live upstream project.
- **`healthcare-admin.md` corrected.** It claimed to be "backed by 51
  specialized sub-agents" and tracked `"sub_agents_active": 51` in a
  progress example, implying this repo ships that multi-agent system. It
  ships as a single file; the misleading framing was removed. The
  existing `Source` attribution to `ajhcs/healthcare-agents` (which does
  have that sub-agent structure) is accurate and was left as-is.

## Questions / removal requests

If you're a contributor to any of the above projects and have concerns
about how your work is represented or attributed here, please open an
issue.
