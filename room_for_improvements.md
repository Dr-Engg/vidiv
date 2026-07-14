# Room for Improvement — Path to 10/10

Current rating: **9/10**. This document records exactly what's left, with
verified counts and file lists rather than estimates, so the next pass
(by a contributor or a future Claude Code session) can pick up without
re-deriving any of this.

**Language scope narrowed (2026-07)**: the project now supports only
Python, JavaScript/TypeScript (incl. React/Vue/Angular/Svelte/Next.js/
Node/Expo), Go, Rust, C#/.NET, and SQL. 24 agents for other languages
(and language-locked domain agents: blockchain/Solidity, WordPress/PHP,
native mobile Swift/Kotlin/Flutter, game dev) were removed, plus
`skills/springboot-patterns`; `embedded-systems` was kept and refocused
on embedded Rust; `skills/mobile-development` and
`templates/claude-md/enterprise.md` were trimmed/rewritten to fit. Full
details in `NOTICE.md`. The agent count and generic-style counts below
reflect this reduced set — see `agent_rewrite_progress.md` for the
active, file-by-file rewrite tracker (19/110 done as of this update).

## What's already solid (not repeated in detail here)

- Tooling: `generate_readme.py`/`generate_plugins.py` both have `--check`
  modes wired into CI; `validate_frontmatter.py` enforces `name`,
  `description`, `tools`, and `model`; `validate_plugins.py` checks every
  manifest reference resolves to a real file.
- Installers (`install.sh`/`install.ps1`) compute file counts at runtime,
  are safe (no destructive ops), and support dry-run.
- Attribution (`NOTICE.md`) is rigorous and self-consistent, including a
  dedicated section documenting the 2026-07 content cleanup (fabricated
  metrics removed, duplicates resolved, broken skills fixed).
- No known fabricated metrics, broken skills, or misleading capability
  claims remain — these were audited and fixed directly, not just
  flagged.

## 1. Generic-style agent content (the big one)

**91 of the current 176 agents** still match the low-depth VoltAgent
template signature (verified via `grep -rl "^## Communication Protocol$"
agents/*/*.md`), versus the concrete, code-backed style of the best
agents in this repo (e.g. `vue-specialist`, `golang-developer`,
`python-engineer`, `database-admin`, `customer-success`). This is a live
count — 19 agents have already been rewritten in-place (tracked in
`agent_rewrite_progress.md`), so this number will keep dropping as that
work continues; rerun the grep for the current figure rather than
trusting this snapshot.

### How to tell the difference

**Generic template shape** (what to fix):
- Opens with one paragraph of role description, then a bullet-list
  "checklist" full of buzzwords with no concrete mechanism behind them
  (e.g. "Performance optimized successfully", "Tests comprehensive").
- Has a `## Communication Protocol` section with a fake JSON
  "context query" block and a `## Development Workflow` section
  structured as "Architecture Analysis → Implementation Phase → Quality
  Assurance", each just more bullet lists.
- Ends with an "Integration with other agents" list of 6-8 generic
  collaboration bullets.
- Contains no actual code, no concrete command invocations, no specific
  tradeoffs or decision rules — just topic-area vocabulary.

**Concrete/good shape** (the target to rewrite toward):
- Opens with 1-2 sentences of role description, then goes straight into
  named sections with real, opinionated guidance: actual code blocks,
  actual CLI commands (`go test ./...`, `EXPLAIN ANALYZE`, `mypy
  --strict`), specific numeric thresholds with reasoning, and an
  explicit "Before Completing a Task" checklist of real verification
  commands.
- Every bullet is a decision rule a reader could actually apply, not a
  vague quality aspiration.

### Per-category breakdown (generic remaining / total)

| Category | Generic-style remaining | Total |
|---|---|---|
| 01-core-development | 0 | 17 |
| 02-language-specialists | 6 | 19 |
| 03-infrastructure | 13 | 16 |
| 04-quality-security | 12 | 19 |
| 05-data-ai | 13 | 20 |
| 06-developer-experience | 12 | 20 |
| 07-specialized-domains | 8 | 19 |
| 08-business-product | 10 | 18 |
| 09-meta-orchestration | 9 | 12 |
| 10-research-analysis | 8 | 16 |
| **Total** | **91** | **176** |

01-core-development is fully rewritten (0 remaining). Work is actively
in progress on 02-language-specialists.

### Recommended approach

This is a large authoring project, not a bug-fix pass — treat it as a
separate initiative. Use `agent_rewrite_progress.md` as the live tracker
(check a box, update the running total) rather than this snapshot:

1. Regenerate the list at any time with:
   ```bash
   grep -rl "^## Communication Protocol$" agents/*/*.md
   ```
2. Continue category order as already established in
   `agent_rewrite_progress.md` (finish 02-language-specialists next,
   then 03-infrastructure onward) so progress stays trackable in one
   place instead of split across two documents.
3. Rewrite each in the concrete style (see the 19 agents already
   rewritten, plus the agents kept over their deleted duplicates in the
   2026-07 cleanup — listed in `NOTICE.md` — as reference examples of
   the target shape per language/domain).
4. Don't just delete the fabricated-metrics-style filler and stop there
   (that was already done in bulk this session) — the remaining issue is
   *depth*, which requires actually knowing the domain, not a mechanical
   edit.

## 2. Dangling cross-references to deleted agents (cosmetic, low priority)

**37 files** (deduplicated across both cleanup rounds) still mention an
agent that no longer exists, in their "Integration with other agents"
bullet lists (e.g. "Guide golang-pro with type mappings"). These are
prose mentions, not clickable links or functional dependencies, so
nothing is broken — but they're stale. Two rounds contributed to this:

- The 2026-07 duplicate cleanup removed `vue-expert`, `typescript-pro`,
  `golang-pro`, `php-pro`, `swift-expert`, `python-pro`,
  `database-administrator`, `accessibility-tester`,
  `workflow-orchestrator`, `customer-success-manager` (kept counterparts:
  `vue-specialist`, `typescript-specialist`, `golang-developer`,
  `php-developer`, `swift-developer`, `python-engineer`,
  `database-admin`, `accessibility-specialist`, `workflow-director`,
  `customer-success`).
- The 2026-07 language-scope narrowing removed 24 more (see `NOTICE.md`
  for the full list) — these have no direct kept counterpart, since
  they were removed for being out of scope rather than duplicated, so a
  dangling reference to one of these should just be deleted from the
  bullet list, not replaced.

Find them with:
```bash
grep -rl "vue-expert\|typescript-pro\|golang-pro\|php-pro\|swift-expert\|python-pro\|database-administrator\|accessibility-tester\|workflow-orchestrator\|customer-success-manager\|clojure-developer\|cpp-pro\|elixir-expert\|flutter-expert\|haskell-developer\|java-architect\|kotlin-specialist\|laravel-specialist\|lua-developer\|nim-developer\|ocaml-developer\|php-developer\|powershell-5.1-expert\|powershell-7-expert\|rails-expert\|scala-developer\|spring-boot-engineer\|swift-developer\|symfony-specialist\|zig-developer\|blockchain-developer\|wordpress-master\|mobile-app-developer\|game-developer" agents --include=*.md | grep -v README.md
```

Fix: for the duplicate-cleanup names, replace with the kept counterpart
listed above. For the language-scope-narrowing names (everything else
in the grep), there is no counterpart — just delete that bullet from the
"Integration with other agents" list.

## 3. Content-quality audit coverage gaps

This session's deep-read audit covered agents thoroughly (all 210
original files at least skimmed, 22 duplicate candidates read in full)
but only sampled a fraction of the rest of the catalog:

- **Skills**: ~12 of 40 read in full.
- **Commands**: ~10 of 42 read in full.
- **Never individually quality-audited this session**: `rules/` (15
  files), `mcp-configs/` (16 bundles), `templates/` (9 files),
  `contexts/` (5 files), `examples/` (3 files).

None of these showed problems in the samples taken, but "no problems
found in a partial sample" is not the same claim as "audited and
verified," and the agents/ audit specifically shows that a partial
sample can miss a systemic issue (the fabricated-metrics pattern wasn't
fully characterized until the 3rd or 4th sweep). A full pass over the
untouched categories, using the same read-every-file-fully method used
for agents, is the honest way to raise confidence here.

## 4. No automated end-to-end smoke test

`hooks/README.md` states the hooks schema and installer merge were
"verified against a real session" — but this was a one-time manual
verification (a human/agent ran `claude --debug hooks` once), not
something CI re-checks on every change. If a future edit to
`hooks/hooks.json` or `scripts/install_hooks.py` reintroduces a schema
bug, nothing will catch it automatically.

A real fix would add a CI job that:
1. Installs into a scratch directory via `install.sh` (non-interactively
   — the script would need a flag for this, similar to `-DryRun` but
   actually copying files).
2. Runs `claude --debug hooks` (or equivalent headless invocation) against
   a trivial prompt.
3. Greps the debug output for confirmation that each hook event fired.

This is a bigger lift than the other items here since it requires
Claude Code itself to be available in CI, which may not be feasible
depending on how CI runners authenticate — worth scoping before
committing to it.

## 5. `mcp-configs/` credential placeholders — unverified this session

The 16 MCP config bundles contain placeholder credential fields (per
README: "fill in the placeholder credentials before use"), but this
session never read through them to confirm every placeholder is
obviously a placeholder (e.g. `"<YOUR_API_KEY>"`) rather than something
that could be mistaken for or actually be a real leaked credential. Given
`SECURITY.md` explicitly calls out `hooks/scripts/` as high-blast-radius,
`mcp-configs/` deserves the same scrutiny — a credential-shaped string
sitting in a config file is exactly the kind of thing that's easy to
overlook.

Quick check to run:
```bash
grep -rE '[A-Za-z0-9_-]{20,}' mcp-configs/*.json
```
and manually confirm every hit is a placeholder pattern, not a real key.

## 6. Environmental blockers (not fixable by editing files)

`SECURITY.md` already documents these honestly, repeating here only so
this file is a complete picture of what's between the repo and a
"perfect" security posture:

- CodeQL results don't appear in the Security tab because this repo is
  private on GitHub Free (no GHAS). Fix requires making the repo public
  or upgrading the plan — a product/billing decision, not a code change.
- Branch protection on `master` isn't enabled, for the same plan reason.

These aren't included in the 9/10 vs 10/10 gap assessment above since
they're outside what a content/code change can address, but a fully
"perfect" repo posture would need them resolved too.
