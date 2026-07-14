# Room for Improvement — Path to 10/10

Current rating: **9.6/10**. This document records exactly what's left, with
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
details in `NOTICE.md`. The agent count below reflects this reduced set.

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

## 1. Generic-style agent content — RESOLVED (2026-07)

All **110 of the 176 agents** that matched the low-depth VoltAgent
template signature have been rewritten in-place into concrete,
code-backed personas. Verified with a fresh sweep:

```bash
grep -rl "^## Communication Protocol$" agents/*/*.md   # 0 results
```

Every category is now fully rewritten — see `agent_rewrite_progress.md`
for the complete file-by-file record of what changed and why. The
target shape achieved in each file: a 1-2 sentence role framing, then
named sections with real, opinionated guidance (actual code, actual CLI
commands, specific numeric thresholds with stated reasoning), ending in
a "Before Completing a Task" checklist of concrete verification steps —
replacing the old buzzword checklists, fake JSON "context query" blocks,
and generic "Integration with other agents" bullet lists.

Where two agents covered overlapping ground (e.g. `project-manager` vs.
`scrum-master`, `technical-writer` vs. `api-documenter`/
`readme-generator`, `documentation-engineer` vs. both), the rewrite made
the scope boundary explicit via a cross-reference in the opening
paragraph rather than leaving the overlap implicit.

This item is closed. Any *new* agent added to the repo going forward
should be authored directly in the concrete style (see `CONTRIBUTING.md`
and any rewritten agent as a reference example) rather than reintroducing
the generic template pattern.

## 2. Dangling cross-references to deleted agents — RESOLVED (2026-07)

All genuine dangling references are fixed. The 8 Windows/IT-ops files
that referenced the removed `powershell-5.1-expert`/`powershell-7-expert`
had their collaborator-list bullets removed (`azure-infra-engineer`,
`windows-infra-admin`, `ad-security-reviewer`,
`powershell-security-hardening`, `powershell-module-architect`,
`powershell-ui-architect`, `m365-admin`). `it-ops-orchestrator.md` needed
more than a bullet deletion since its routing logic and examples
actively dispatched to the now-nonexistent "language expert" tier —
its "Task Routing Logic" and "Routing Examples" sections were rewritten
so PowerShell implementation work routes directly to the relevant
domain agent (`windows-infra-admin`, `azure-infra-engineer`,
`m365-admin`) instead of a separate language-specialist step.

Verified with the same sweep as before:

```bash
grep -rl "vue-expert\|typescript-pro\|golang-pro\|php-pro\|swift-expert\|python-pro\|database-administrator\|accessibility-tester\|workflow-orchestrator\|customer-success-manager\|clojure-developer\|cpp-pro\|elixir-expert\|flutter-expert\|haskell-developer\|java-architect\|kotlin-specialist\|laravel-specialist\|lua-developer\|nim-developer\|ocaml-developer\|php-developer\|powershell-5.1-expert\|powershell-7-expert\|rails-expert\|scala-developer\|spring-boot-engineer\|swift-developer\|symfony-specialist\|zig-developer\|blockchain-developer\|wordpress-master\|mobile-app-developer\|game-developer" agents --include=*.md | grep -v README.md
```

Now returns only `agent-installer.md`, which is the known, intentional
false positive — it mentions `python-pro` as an example of installing
an agent from the *external* VoltAgent catalog it browses, not a
reference to a deleted agent in this repo. That mention is accurate and
should stay as-is.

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

These aren't included in the 9.6/10 vs 10/10 gap assessment above since
they're outside what a content/code change can address, but a fully
"perfect" repo posture would need them resolved too.
