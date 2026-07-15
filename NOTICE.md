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
- **`templates/project-starters/phoenix-prime-starter.md` removed.** A
  follow-up content audit found this file was off-topic third-party
  self-promotion, not project scaffolding: it linked to a paid upsell
  (`phoenixprime.me/kit`) and closed with an unverifiable marketing claim
  ("Built by Phoenix Prime, an AI CEO agent running in production on
  Hetzner"). It didn't match `templates/project-starters/`'s documented
  purpose and had no other file in the repo depending on it.
- **`mcp-configs/` server package names corrected.** A follow-up audit
  found several MCP server entries with fabricated or wrong
  package/invocation names that would fail if actually run:
  `@anthropic/mcp-figma` / `@anthropic/mcp-server-figma` (neither
  exists — corrected to `figma-developer-mcp`), `@anthropic/mcp-ghidra`
  (no such package exists at all — corrected to the real
  LaurieWired/GhidraMCP bridge-script invocation), `snyk-mcp-server` (not
  a real package — Snyk's MCP support ships as an experimental `snyk mcp`
  CLI subcommand, corrected accordingly), `mcp-terraform` (not real —
  corrected to HashiCorp's `terraform-mcp-server` binary), and a bare
  `defi-mcp` (not published — corrected to the real `defi-trading-mcp`
  package). Also de-hardcoded two stale numeric claims (a "1.5M+
  products" figure in `ecommerce.json` and a "167 models from 23
  providers" figure in `llm-cost.json`) that had already drifted from
  their live upstream sources, following the same pattern as the earlier
  `styleseed` fix above.
- **`mcp-configs/` second pass, this time mechanical (2026-07-15).** A
  new registry checker (`scripts/check_freshness.py`, run monthly by the
  `freshness.yml` workflow) verified every npm/PyPI package and GitHub
  reference in the repo against the live registries and caught six more
  stale entries the manual audit above had missed:
  `@modelcontextprotocol/server-fetch` and
  `@modelcontextprotocol/server-sqlite` are Python servers, not npm
  packages (corrected to `uvx mcp-server-fetch` / `uvx mcp-server-sqlite`
  across nine bundle files); `@modelcontextprotocol/server-docker` was
  never published (corrected to the community `mcp-server-docker` on
  PyPI); `awslabs.aws-mcp-server` doesn't exist (corrected to
  `awslabs.aws-api-mcp-server`); and `kubectl-mcp-app` exists on no
  registry and its "8 interactive UI dashboards" description matched no
  findable project, so the entry was removed from `kubernetes.json`
  rather than replaced with a guess.
- **`rules/` C#/.NET coverage gap fixed.** `naming.md`,
  `coding-style.md`, and `dependency-management.md` covered every
  in-scope language except C#/.NET despite it being one of the six kept
  in the language-scope narrowing below; a missing section was added to
  each. `coding-style.md` also incorrectly stated Go uses `snake_case`
  for variables/functions (it doesn't — camelCase unexported /
  PascalCase exported, matching `naming.md`'s own correct Go section,
  which the two files had contradicted each other on).
- **`skills/claude-memory-kit/SKILL.md` corrected.** It documented
  `/close-day` and `/tour` as if they were slash commands this skill
  provides, but neither exists anywhere in `commands/` — a SKILL.md
  can't ship a slash command at all, so the premise was architecturally
  wrong, not just a missing file. Reframed both as prompted workflows
  (things to ask Claude to do, following this skill's pattern) rather
  than commands, and pointed to `commands/documentation/memory-bank.md`
  as a close relative for anyone who wants a literal installable
  command instead.
- **`commands/refactoring/cleanup.md` and `dead-code.md` de-duplicated.**
  Both commands covered near-identical ground (unused imports, unused
  exports, unreachable code, dead feature flags), the same
  "two different takes on the same role" pattern already resolved for
  agents but never applied to `commands/`. `dead-code.md` was kept as
  the precise dead-code-detection-and-removal command (gaining
  `cleanup.md`'s Rust/report-format strengths); `cleanup.md` was
  repurposed to cover genuinely different ground — leftover debug
  statements, stale TODO/FIXME comments, unused dependencies, and
  formatting drift — with each file now pointing to the other for the
  scope it doesn't cover.
- **C#/.NET coverage gaps fixed in `commands/`.** `git/release.md`
  (version-bump detection), `security/audit.md`, and
  `security/dependency-audit.md` (vulnerability/outdated-package
  scanning) all covered every in-scope language except C#/.NET; added
  `.csproj`/`dotnet list package --vulnerable`/`--outdated` coverage to
  each. Also updated `dependency-audit.md`'s `safety check` reference to
  `safety scan` (Safety 3.x renamed the subcommand; `check` still works
  but is deprecated) and added a note in `security/secrets-scan.md`
  recommending a maintained tool (gitleaks/trufflehog/detect-secrets)
  over the file's own static regex list, plus fixed an example `git log
  -S` invocation that was missing its required search-string argument.

## Language scope narrowed (2026-07)

The project's supported-language scope was narrowed to Python,
JavaScript/TypeScript (including React, Vue, Angular, Svelte, Next.js,
Node, and Expo/React Native), Go, Rust, C#/.NET, and SQL. Agents for
other languages, and domain agents fundamentally locked to an
out-of-scope language, were removed:

- **Language agents removed** (`agents/02-language-specialists/`):
  `clojure-developer`, `cpp-pro`, `elixir-expert`, `flutter-expert`,
  `haskell-developer`, `java-architect`, `kotlin-specialist`,
  `laravel-specialist`, `lua-developer`, `nim-developer`,
  `ocaml-developer`, `php-developer`, `powershell-5.1-expert`,
  `powershell-7-expert`, `rails-expert`, `scala-developer`,
  `spring-boot-engineer`, `swift-developer`, `symfony-specialist`,
  `zig-developer`.
- **Domain agents removed** for being fundamentally built on an
  out-of-scope language: `blockchain-developer` (Solidity),
  `wordpress-master` (PHP), `mobile-app-developer` (native
  Swift/Kotlin/Flutter — redundant with `mobile-developer` and
  `expo-react-native-expert` once native-only content is out of scope),
  `game-developer` (Unity C#/Unreal C++/Godot GDScript — only partial
  overlap with kept languages).
- **`embedded-systems` kept, refocused**: rewritten around embedded Rust
  (`no_std`, `embedded-hal`, Embassy/RTIC) instead of its prior
  implicit-C content, since embedded Rust is a legitimate, growing
  choice within the kept language list.
- **`skills/springboot-patterns` removed** (Java/Spring Boot-specific).
- **`skills/mobile-development` trimmed**: kept its React Native
  content, removed a Flutter-specific section.
- **`templates/claude-md/enterprise.md` rewritten**: was a Java/Spring
  Boot stack example; rewritten around C#/.NET (ASP.NET Core, EF Core)
  to match the kept language list while preserving the same
  enterprise-portal scenario and level of detail.

## Questions / removal requests

If you're a contributor to any of the above projects and have concerns
about how your work is represented or attributed here, please open an
issue.
