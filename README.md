# vidiv

**Agents, slash commands, skills, hooks, rules, and MCP configs for
[Claude Code](https://claude.com/claude-code) — three community catalogs
merged into one deduplicated set, audited file-by-file, and kept accurate
by CI.**

[![CI](https://github.com/Dr-Engg/vidiv/actions/workflows/ci.yml/badge.svg)](https://github.com/Dr-Engg/vidiv/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Dr-Engg/vidiv/actions/workflows/codeql.yml/badge.svg)](https://github.com/Dr-Engg/vidiv/actions/workflows/codeql.yml)
[![Freshness](https://github.com/Dr-Engg/vidiv/actions/workflows/freshness.yml/badge.svg)](https://github.com/Dr-Engg/vidiv/actions/workflows/freshness.yml)
[![License: MIT](https://img.shields.io/github/license/Dr-Engg/vidiv)](LICENSE)

This repo is content, not a product: install the pieces you want as
Claude Code plugins, or drop the raw files into `.claude/`, and start
using them. Every table below is generated from the files on disk and
checked in CI, so what you read here is what's actually in the repo.

## Quick start

In any Claude Code session:

```
/plugin marketplace add Dr-Engg/vidiv
/plugin install vidiv-skills
```

Each agent category is its own plugin (`vidiv-core-dev`, `vidiv-infra`,
`vidiv-qa-sec`, ...), alongside the `vidiv-commands`, `vidiv-skills`,
`vidiv-hooks`, `vidiv-rules`, `vidiv-mcp-configs`, and `vidiv-catalog`
bundles — install only what you'll use. Prefer plain files over plugins?
See [Install](#install) for the scripted raw-file route.

## What's inside

<!-- BEGIN:STATS -->
- **176** agents across **10** categories
- **42** commands across **8** categories
- **38** skills
- **20** hook scripts
- **15** rules
- **16** MCP config bundles

<!-- END:STATS -->

Plus: 5 context-mode files (`contexts/`), 7 CLAUDE.md project templates
(`templates/`), 3 end-to-end example walkthroughs (`examples/`), and a
`/catalog:*` set of slash commands for searching all of the above from
inside a session.

## How this stays accurate

Catalogs like this usually rot: package names go stale, docs drift from
content, and impressive-sounding claims never get checked. This repo
treats that as an engineering problem:

- **Generated docs** — every table in this README and the category
  READMEs is generated from the files on disk; CI fails any change where
  regenerating would produce a different result.
- **Validators on every push** — agent/skill frontmatter shape, plugin
  manifest references, and the hooks schema + installer merge (with a
  regression test for the paths-with-spaces installer bug a live session
  caught).
- **Monthly freshness checks** — a scheduled workflow re-verifies that
  every npm/PyPI package in `mcp-configs/` and every `uses:` action
  reference still resolves on its live registry, because external facts
  rot without any commit happening. Its first run caught six stale
  package references; all fixed.
- **Verified against a real session** — the hooks aren't just
  schema-checked: `scripts/verify_hooks_live.py` installs them into a
  scratch project and proves they fire in an actual headless `claude`
  run (see `hooks/README.md`).
- **Audited content** — every file has been read in full at least once,
  with fabricated metrics, nonexistent packages, and contradictory
  guidance fixed rather than flagged. `NOTICE.md` documents each
  correction.
- **CodeQL + SonarCloud** — static analysis on the executable parts
  (hook scripts, installers, tooling).

## Agents

Subagent definitions (`.claude/agents/`-droppable), organized by
category. Each category folder has its own README with a fuller
"when to use" guide.

<!-- BEGIN:AGENT_CATEGORIES -->
| Category | Agents | Link |
|---|---|---|
| Core Development | 17 | [01-core-development](agents/01-core-development/README.md) |
| Language Specialists | 19 | [02-language-specialists](agents/02-language-specialists/README.md) |
| Infrastructure | 16 | [03-infrastructure](agents/03-infrastructure/README.md) |
| Quality & Security | 19 | [04-quality-security](agents/04-quality-security/README.md) |
| Data & AI | 20 | [05-data-ai](agents/05-data-ai/README.md) |
| Developer Experience | 20 | [06-developer-experience](agents/06-developer-experience/README.md) |
| Specialized Domains | 19 | [07-specialized-domains](agents/07-specialized-domains/README.md) |
| Business & Product | 18 | [08-business-product](agents/08-business-product/README.md) |
| Meta & Orchestration | 12 | [09-meta-orchestration](agents/09-meta-orchestration/README.md) |
| Research & Analysis | 16 | [10-research-analysis](agents/10-research-analysis/README.md) |

<!-- END:AGENT_CATEGORIES -->

## Commands

Slash commands (`.claude/commands/<category>/<name>.md`), invoked as
`/<category>:<name>`.

<!-- BEGIN:COMMAND_CATEGORIES -->
| Category | Commands |
|---|---|
| architecture | `/architecture:adr`, `/architecture:design-review`, `/architecture:diagram`, `/architecture:migrate`, `/architecture:plan`, `/architecture:refactor` |
| devops | `/devops:ci-pipeline`, `/devops:deploy`, `/devops:dockerfile`, `/devops:k8s-manifest`, `/devops:monitor` |
| documentation | `/documentation:api-docs`, `/documentation:doc-gen`, `/documentation:memory-bank`, `/documentation:onboard`, `/documentation:update-codemap` |
| git | `/git:changelog`, `/git:commit`, `/git:fix-issue`, `/git:pr-create`, `/git:pr-review`, `/git:release`, `/git:worktree` |
| refactoring | `/refactoring:cleanup`, `/refactoring:dead-code`, `/refactoring:extract`, `/refactoring:rename`, `/refactoring:simplify` |
| security | `/security:audit`, `/security:csp`, `/security:dependency-audit`, `/security:hardening`, `/security:secrets-scan` |
| testing | `/testing:e2e`, `/testing:integration-test`, `/testing:snapshot-test`, `/testing:tdd`, `/testing:test-coverage`, `/testing:test-fix` |
| workflow | `/workflow:checkpoint`, `/workflow:orchestrate`, `/workflow:wrap-up` |

<!-- END:COMMAND_CATEGORIES -->

## Skills

<!-- BEGIN:SKILLS_TABLE -->
| Skill | Description |
|---|---|
| [accessibility-wcag](skills/accessibility-wcag/SKILL.md) | Web accessibility patterns for WCAG 2.2 compliance including ARIA, keyboard navigation, screen readers, and testing |
| [api-design-patterns](skills/api-design-patterns/SKILL.md) | REST API design with resource naming, pagination, versioning, and OpenAPI spec generation |
| [authentication-patterns](skills/authentication-patterns/SKILL.md) | Authentication and authorization patterns including OAuth2, JWT, RBAC, session management, and PKCE flows |
| [aws-cloud-patterns](skills/aws-cloud-patterns/SKILL.md) | AWS cloud patterns for Lambda, ECS, S3, DynamoDB, and Infrastructure as Code with CDK/Terraform |
| [ci-cd-pipelines](skills/ci-cd-pipelines/SKILL.md) | CI/CD pipeline patterns for GitHub Actions, GitLab CI, testing strategies, and deployment automation |
| [claude-memory-kit](skills/claude-memory-kit/SKILL.md) | Persistent memory system for Claude Code using a two-layer architecture (hot cache + durable knowledge store), safety hooks against context loss, and an end-of-day synthesis workflow. |
| [continuous-learning](skills/continuous-learning/SKILL.md) | Auto-extract patterns from coding sessions, track corrections, and build reusable knowledge with confidence scoring |
| [data-engineering](skills/data-engineering/SKILL.md) | Data engineering patterns for ETL pipelines, data warehousing, Apache Spark, and data quality validation |
| [database-optimization](skills/database-optimization/SKILL.md) | Query optimization, indexing strategies, and database performance tuning for PostgreSQL and MySQL |
| [deep-dive](skills/deep-dive/SKILL.md) | Claude-native deep research using DAG-based query planning, parallel subagent execution, and gap-driven iteration. No external API needed. |
| [devops-automation](skills/devops-automation/SKILL.md) | Containerized delivery pipeline - Docker multi-stage builds, image push, Kubernetes manifests, Helm charts, and ArgoCD GitOps |
| [django-patterns](skills/django-patterns/SKILL.md) | Django architecture patterns including DRF, ORM optimization, signals, middleware, and project structure |
| [docker-best-practices](skills/docker-best-practices/SKILL.md) | Docker best practices including multi-stage builds, compose patterns, image optimization, and security |
| [frontend-excellence](skills/frontend-excellence/SKILL.md) | Modern frontend patterns for React Server Components, performance optimization, and Core Web Vitals |
| [git-advanced](skills/git-advanced/SKILL.md) | Advanced git workflows including worktrees, bisect, interactive rebase, hooks, and recovery techniques |
| [golang-idioms](skills/golang-idioms/SKILL.md) | Idiomatic Go patterns for error handling, interfaces, concurrency, testing, and module management |
| [graphql-design](skills/graphql-design/SKILL.md) | GraphQL schema design, resolver patterns, subscriptions, DataLoader for N+1 prevention, and error handling |
| [kubernetes-operations](skills/kubernetes-operations/SKILL.md) | Kubernetes operations including manifests, Helm charts, operators, troubleshooting, and resource management |
| [llm-integration](skills/llm-integration/SKILL.md) | LLM integration patterns including API usage, streaming, function calling, RAG pipelines, and cost optimization |
| [manage-skills](skills/manage-skills/SKILL.md) | Discover, list, create, edit, toggle, copy, move, and delete AI agent skills across 11 tools (Cursor, Claude, Agents, Windsurf, Copilot, Codex, Cline, Aider, Continue, Roo Code, Augment) |
| [mcp-development](skills/mcp-development/SKILL.md) | MCP server development including tool design, resource endpoints, prompt templates, and transport configuration |
| [microservices-design](skills/microservices-design/SKILL.md) | Microservices design patterns including service mesh, event-driven architecture, saga pattern, and API gateway |
| [mobile-development](skills/mobile-development/SKILL.md) | React Native mobile development patterns including list virtualization, navigation, responsive design, and platform-specific code |
| [monitoring-observability](skills/monitoring-observability/SKILL.md) | Monitoring and observability with OpenTelemetry, Prometheus, Grafana dashboards, and structured logging |
| [nextjs-mastery](skills/nextjs-mastery/SKILL.md) | Next.js 14+ App Router patterns including RSC, ISR, middleware, parallel routes, and data fetching |
| [performance-optimization](skills/performance-optimization/SKILL.md) | Web performance optimization including bundle analysis, lazy loading, caching strategies, and Core Web Vitals |
| [postgres-optimization](skills/postgres-optimization/SKILL.md) | PostgreSQL optimization including indexes, query plans, partitioning, JSONB operations, and connection pooling |
| [prompt-engineering](skills/prompt-engineering/SKILL.md) | Prompt engineering patterns including structured prompts, chain-of-thought, few-shot learning, and system prompt design |
| [python-best-practices](skills/python-best-practices/SKILL.md) | Pythonic code with modern type hints, dataclasses, async patterns, packaging, and testing |
| [react-patterns](skills/react-patterns/SKILL.md) | React 19 patterns including Server Components, Actions, Suspense, hooks, and component composition |
| [redis-patterns](skills/redis-patterns/SKILL.md) | Redis patterns including caching strategies, pub/sub, streams for event processing, Lua scripts, and data structures |
| [rust-systems](skills/rust-systems/SKILL.md) | Rust systems programming patterns including ownership, traits, async runtime, error handling, and unsafe guidelines |
| [security-hardening](skills/security-hardening/SKILL.md) | Application security covering input validation, auth, headers, secrets management, and dependency auditing |
| [styleseed](skills/styleseed/SKILL.md) | Design-judgment ruleset and component kit that make AI-generated UI look intentionally designed rather than templated |
| [tdd-mastery](skills/tdd-mastery/SKILL.md) | Test-driven development workflow with Red-Green-Refactor cycle across languages |
| [testing-strategies](skills/testing-strategies/SKILL.md) | Testing strategies including contract testing, snapshot testing, mutation testing, property-based testing, and test organization |
| [typescript-advanced](skills/typescript-advanced/SKILL.md) | Advanced TypeScript patterns including generics, conditional types, mapped types, template literals, and type guards |
| [websocket-realtime](skills/websocket-realtime/SKILL.md) | Real-time communication patterns with WebSocket, Socket.io, Server-Sent Events, and scaling strategies |

<!-- END:SKILLS_TABLE -->

## Hooks

`hooks/hooks.json` wires a set of Node.js (plus one Python) scripts into
Claude Code's lifecycle events (PreToolUse, PostToolUse, SessionStart,
Stop, ...) — secret scanning, lint/type-check on edit, commit guards,
dev-server safety, and more. See [hooks/README.md](hooks/README.md) for
the full list and for how the pipeline is verified against a real
session.

## Rules, templates, MCP configs, contexts, examples

- `rules/` — standalone topical rules (security, testing, git workflow, ...) to drop in `.claude/rules/` or reference from your `CLAUDE.md`.
- `templates/claude-md/` — starter `CLAUDE.md` files for different project shapes.
- `templates/project-starters/` — project scaffolding docs (currently empty; contributions welcome per `CONTRIBUTING.md` — `NOTICE.md` explains why its predecessor was removed).
- `mcp-configs/` — themed MCP server bundles (devops, security, finance, ...) — fill in the placeholder credentials before use.
- `contexts/` — 5 "mode" files (dev/review/research/debug/deploy).
- `examples/` — worked walkthroughs, including a multi-agent pipeline example.

## Catalog: search from inside a session

`tools/catalog/` provides `/catalog:search`, `/catalog:list`, and
`/catalog:fetch` — browse everything in this repo without leaving Claude
Code. Install it like any other command set.

## Install

**Everything, as Claude Code plugins:**

```
/plugin marketplace add Dr-Engg/vidiv
/plugin install <plugin-name>
```

See `.claude-plugin/marketplace.json` for the full plugin list (one per
agent category, plus commands/skills/hooks/configs bundles).

**Selectively, as files:**

- Windows / PowerShell: `.\install.ps1`
- macOS / Linux: `./install.sh`

Both let you pick global (`~/.claude/`) or project (`.claude/`) install,
choose which categories to copy, and support a preview mode
(`./install.sh --dry-run` / `.\install.ps1 -DryRun`).

**To remove:** `./uninstall.sh` / `.\uninstall.ps1` (same dry-run flags)
reverse the raw-file install: they delete only files still identical to
this repo's copies (anything you've locally modified is kept and
reported) and unmerge the hook entries from `settings.json` without
touching your other settings. Plugin installs are removed with
`/plugin uninstall` instead.

## License & attribution

MIT — see `LICENSE` and `NOTICE.md` for the full breakdown of which
content came from which upstream project and under what license.

## Contributing

See `CONTRIBUTING.md` for where new agents/commands/skills/hooks go and
which validators to run. One rule matters everywhere: content between
`<!-- BEGIN:X -->` / `<!-- END:X -->` markers is generated — edit the
underlying files and run `python scripts/generate_readme.py` instead of
editing the tables.
