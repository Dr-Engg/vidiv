# Room for Improvement — Path to 10/10

This document records exactly what's left, with verified counts and file
lists rather than estimates, so the next pass (by a contributor or a
future Claude Code session) can pick up without re-deriving any of this.

**Status (2026-07-15)**: every item fixable by editing this repo is
resolved, including the two structural gaps behind the last honest
rating deduction — external-reference rot now has automated monthly
detection (`scripts/check_freshness.py` + `freshness.yml`, which caught
and led to fixing 6 stale MCP package references on its first run), and
"hooks verified in a real session" is now a scripted, re-runnable check
(`scripts/verify_hooks_live.py`, which caught a real installer quoting
bug on *its* first run). What remains (item 6) needs a decision only the
repo owner can make, not a code change.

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
- Freshness: `check_freshness.py` verifies every npm/PyPI package in
  `mcp-configs/` and every `uses: owner/repo@ref` action reference
  (workflows and content examples) against the live registries, with a
  `--self-test` proving the failure path detects fakes; `freshness.yml`
  re-runs it monthly plus on manual dispatch, so external references
  can't rot silently between commits.
- Live-session verification: `verify_hooks_live.py` proves hooks
  installed via the raw-file path actually fire in a real headless
  `claude` session (canary marker files per event, plus a no-hook-crashed
  assertion) — runnable by anyone with an authenticated CLI.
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

## 3. Content-quality audit coverage gaps — RESOLVED (2026-07)

The five previously-unaudited directories (`rules/`, `mcp-configs/`,
`templates/`, `contexts/`, `examples/`) have now each had every file
read in full, in parallel, with real defects fixed rather than just
flagged:

- **`rules/`**: `coding-style.md` incorrectly stated Go uses
  `snake_case` for variables/functions (it doesn't — camelCase
  unexported / PascalCase exported), directly contradicting `naming.md`'s
  own correct Go section. Fixed. Also found and fixed a real coverage
  gap: `naming.md`, `coding-style.md`, and `dependency-management.md`
  covered every in-scope language except C#/.NET despite it being one of
  the six kept in the 2026-07 scope narrowing — added the missing
  sections/rows to each. `agents.md`, `api-design.md`, `code-review.md`,
  `database.md`, `documentation.md`, `error-handling.md`,
  `git-workflow.md`, `monitoring.md`, `performance.md`, `security.md`,
  `testing.md`, and `accessibility.md` were all clean — concrete,
  specific, no fabricated claims.
- **`mcp-configs/`**: all 17 files (16 bundles + `plugin.json`) are valid
  JSON. Found and fixed 5 fabricated/wrong MCP server package names that
  would fail if actually run: `@anthropic/mcp-figma` /
  `@anthropic/mcp-server-figma` (neither exists — now
  `figma-developer-mcp`), `@anthropic/mcp-ghidra` (no such package
  exists at all — now the real LaurieWired/GhidraMCP bridge-script
  invocation), `snyk-mcp-server` (not real — Snyk's MCP support is an
  experimental `snyk mcp` CLI subcommand, corrected), `mcp-terraform`
  (not real — now HashiCorp's `terraform-mcp-server` binary), and a bare
  `defi-mcp` (not published — now the real `defi-trading-mcp` package).
  Also de-hardcoded two stale numeric claims (`ecommerce.json`'s
  "1.5M+ products", `llm-cost.json`'s "167 models from 23 providers")
  that had drifted from their live upstream sources. `crypto-defi.json`
  was checked against the language-scope narrowing specifically — it's
  crypto *market-data* tooling (prices, gas fees, wallet balances), not
  blockchain/Solidity *development* tooling, so it's legitimately in
  scope (analogous to `finance.json` tracking stocks), not a missed
  cleanup target.
- **`templates/`**: 8 of 9 files clean (including `enterprise.md`,
  verified to have no leftover Java/Spring Boot references from its
  2026-07 C#/.NET rewrite). `project-starters/phoenix-prime-starter.md`
  was removed — it wasn't an Elixir-scope violation as its name
  suggested, but off-topic third-party self-promotion (a paid upsell
  link plus an unverifiable "AI CEO agent running in production on
  Hetzner" claim) that didn't match this directory's documented
  purpose. A placeholder `README.md` now explains the empty directory
  and invites real scaffolding-doc contributions; the root `README.md`
  description was updated to match. Cross-checking this also surfaced a
  genuinely stale, hand-maintained "Quick Selection Guide" table in
  `agents/02-language-specialists/README.md` (outside the generated
  markers) still listing a dozen deleted agents (`elixir-expert`,
  `cpp-pro`, `java-architect`, `php-pro`, etc.) — rebuilt to reflect the
  current 19-agent set.
- **`contexts/`**: all 6 files (5 mode files + `plugin.json`) clean —
  no fabrications, no scope violations, no dangling references, valid
  manifest with a correctly-resolving path.
- **`examples/`**: `project-setup.md` Step 5 had a real functional bug —
  `cp -r ~/vidiv/hooks/ .claude/hooks/` doesn't actually activate hooks,
  contradicting `install.sh`'s own documented behavior (Claude Code
  reads hook wiring from `settings.json`, not a standalone
  `hooks.json`); fixed to use the real `scripts/install_hooks.py` flow.
  `multi-agent-pipeline.md` used generic placeholder role names
  ("Planner Agent", "Developer Agent") disconnected from this repo's
  actual catalog; rewritten to delegate to real, verified-to-exist
  agents (`business-analyst`, `payment-integration`, `code-reviewer`,
  `deployment-engineer`) with realistic self-contained briefs.
  `session-workflow.md` was clean.

- **`skills/` (all 38 files, in three parallel batches)**: 37 clean —
  concrete, no fabricated stats, no out-of-scope-language content, no
  dangling agent/skill references, valid frontmatter. Specifically
  re-verified `mobile-development/SKILL.md` (no Flutter/Dart leftovers
  from its 2026-07 trim) and `styleseed/SKILL.md` (its documented prior
  fix holds, no regression). One real defect:
  `claude-memory-kit/SKILL.md` documented `/close-day` and `/tour` as if
  they were slash commands the skill ships — but a SKILL.md can't
  provide a slash command at all (that's what `commands/` is for), so
  the premise was wrong, not just an unbuilt file. Reframed both as
  prompted workflows instead, with a pointer to
  `commands/documentation/memory-bank.md` for anyone who wants an
  actual installable command. (The soft note previously recorded here —
  `ci-cd-pipelines` and `devops-automation` sharing a near-identical
  GitHub Actions lint/test/deploy example — was resolved 2026-07.
  The duplicated workflow in `devops-automation` also contradicted the
  skill's own GitOps section by ending in a push-based `./deploy.sh`;
  it was replaced with a build → push-image → bump-manifests pipeline
  that feeds its ArgoCD flow and holds no cluster credentials, the
  frontmatter description was re-scoped to match, and the two skills
  now cross-reference each other's territory in their opening
  paragraphs — the same de-duplication pattern applied to
  `refactoring/cleanup.md`/`dead-code.md` below.)
- **`commands/` (all 42 files, in three parallel batches)**: the large
  majority clean — real tool invocations (`gh`, `git`, `docker`,
  `kubectl`, per-language test/lint/audit commands), no fabricated
  claims, no scope violations, correct no-frontmatter/one-line-description
  format. Found and fixed: (a) `refactoring/cleanup.md` and
  `refactoring/dead-code.md` were near-duplicate commands covering the
  same ground — the same "two takes on one role" pattern already
  resolved for agents but never applied to `commands/`; de-duplicated by
  keeping `dead-code.md` as the precise dead-code command and
  repurposing `cleanup.md` for genuinely different territory (debug
  statements, stale TODOs, unused deps, formatting drift), with each
  pointing to the other; (b) `git/release.md`, `security/audit.md`, and
  `security/dependency-audit.md` had the same C#/.NET coverage gap as
  `rules/` above — fixed; (c) `security/dependency-audit.md` referenced
  the deprecated `safety check` syntax (Safety 3.x renamed it `safety
  scan`) — fixed; (d) `security/secrets-scan.md` relied solely on a
  static regex list with no mention of maintained tools
  (gitleaks/trufflehog/detect-secrets) and had one example `git log -S`
  command missing its required search argument — both fixed. Soft
  improvement (not a defect): `workflow/orchestrate.md` never mentioned
  delegating to subagents at all despite being the repo's flagship
  multi-step workflow command — added an optional delegation note
  without hardcoding any specific agent name, since this command must
  stay portable to any project regardless of which agents (if any) are
  installed there.

This closes the full coverage gap — every file in `agents/`, `rules/`,
`mcp-configs/`, `templates/`, `contexts/`, `examples/`, `skills/`, and
`commands/` has now been read in full at least once, with every real
defect found fixed rather than just flagged.

## 4. No automated end-to-end smoke test — RESOLVED (2026-07-15)

Two layers now cover what this item worried about.

**In CI, on every push/PR** (`scripts/validate_hooks.py`, wired into
`ci.yml`): every event name in `hooks.json` is one Claude Code actually
recognizes; every hook entry is `{"type": "command", ...}` referencing a
`hooks/scripts/*` file that exists; `install_hooks.py` against a scratch
`settings.json` substitutes `${CLAUDE_PLUGIN_ROOT}/scripts` correctly,
leaves no placeholders, preserves unrelated settings, is idempotent on
re-run, and round-trips cleanly through `uninstall_hooks.py`. The
scratch path deliberately contains a space, with a `shlex` token
assertion — see below for why. Verified to actually catch regressions:
renaming an event to `NotAnEvent` makes it exit 1 with that diagnostic,
and removing the path quoting fails the token assertion.

**Locally, against a real session** (`scripts/verify_hooks_live.py`):
installs the hooks into a scratch project through the same
`install_hooks.py` path the installers use, runs a real headless
`claude -p` session there, and asserts (a) canary hooks on every
print-mode-reachable event (SessionStart, UserPromptSubmit, Stop,
SessionEnd) left disk evidence of firing, (b) no repo hook script was
reported as failed by Claude Code, and (c) the session completed
normally. This replaced the previous one-time manual verification with
something anyone with an authenticated CLI can re-run; last run
2026-07-15 (Claude Code 2.1.210, Windows), all green.

The live check proved its worth immediately: its first run caught
`install_hooks.py` substituting the scripts path into hook commands
*unquoted*, silently breaking every hook for install paths containing a
space (`C:\Users\First Last\...`) — a bug the one-time manual check had
missed, presumably because it ran from a space-free path. Fixed by
quoting the substituted path (install, uninstall, and validator updated
together so the round-trip stays exact).

Running the live check *in CI* would still need an authenticated
`claude` CLI in GitHub Actions — still scoped and rejected as
disproportionate, and no longer load-bearing now that the check is
scripted, documented, and cheap to re-run locally (one short haiku
turn).

## 5. `mcp-configs/` credential placeholders — RESOLVED (2026-07)

Confirmed as part of the item 3 audit above: every 20+ character string
matched by

```bash
grep -rE '[A-Za-z0-9_-]{20,}' mcp-configs/*.json
```

is an obvious placeholder pattern (`<your-github-pat>`,
`<your-sentry-auth-token>`, `<your-buywhere-api-key>`,
`<ABSOLUTE_PATH_TO_CRYPTO_PROJECT>`, a textbook
`postgresql://user:password@localhost...` connection string) — none is a
real or real-looking leaked credential. No action needed.

## 6. Environmental blockers — RESOLVED (2026-07-15)

Both items needed a repo-owner decision rather than a code change, and
the owner made it: the repo is now **public**.

- CodeQL results now upload to the Security tab (code scanning is free
  for public repos; the workflow had been running all along, only the
  upload was a no-op while private).
- Branch protection is enabled on `master`: force pushes and deletions
  blocked for everyone, the CI "Validate repo integrity" job is a
  required status check, with `enforce_admins` off so the maintainer's
  direct-push workflow keeps working.

`SECURITY.md`'s "Automated scanning caveat" section was rewritten to
describe the active posture instead of the limitation.
