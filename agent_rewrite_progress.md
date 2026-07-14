# Agent Rewrite Progress

Tracks the rewrite of the 123 generic-style agents identified in
`room_for_improvements.md` §1 into concrete, code-backed personas —
matching the style of the agents kept over their deleted duplicates in
the 2026-07 cleanup (`vue-specialist`, `typescript-specialist`,
`golang-developer`, `php-developer`, `swift-developer`,
`python-engineer`, `database-admin`, `accessibility-specialist`,
`workflow-director`, `customer-success`).

**Target shape per agent**: short role intro (1-2 sentences), then named
sections with real opinionated guidance — actual code blocks, actual CLI
commands, specific numeric thresholds with a reason attached, and a
closing "Before Completing a Task" checklist of real verification
commands. No fake JSON "context query"/"progress tracking" blocks, no
generic buzzword bullet lists, no "Communication Protocol" boilerplate.

Regenerate the source list at any time with:
```bash
grep -rl "^## Communication Protocol$" agents/*/*.md | sort
```

**Scope narrowed 2026-07**: the project now supports only Python,
JavaScript/TypeScript (incl. React/Vue/Angular/Svelte/Next.js/Node/Expo),
Go, Rust, C#/.NET, and SQL. Agents for other languages (and
language-locked domain agents: blockchain/Solidity, WordPress/PHP,
native mobile Swift/Kotlin/Flutter, game dev) were removed rather than
rewritten — see `NOTICE.md` for the full removal list. `embedded-systems`
was kept and refocused on embedded Rust rather than removed. Totals below
reflect the reduced set.

Status: **110 / 110 done — REWRITE COMPLETE.** All ten categories are
fully rewritten: `01-core-development` (11/11), `02-language-specialists`
(13/13), `03-infrastructure` (13/13), `04-quality-security` (12/12),
`05-data-ai` (13/13), `06-developer-experience` (12/12),
`07-specialized-domains` (9/9), `08-business-product` (10/10),
`09-meta-orchestration` (9/9), and `10-research-analysis` (8/8).

## Legend
- `[ ]` pending
- `[~]` in progress
- `[x]` done — rewritten and re-validated (`validate_frontmatter.py`)

## 01-core-development (11)
- [x] api-designer.md
- [x] backend-developer.md
- [x] design-bridge.md
- [x] electron-pro.md
- [x] frontend-developer.md
- [x] fullstack-developer.md
- [x] graphql-architect.md
- [x] microservices-architect.md
- [x] mobile-developer.md
- [x] ui-designer.md
- [x] websocket-engineer.md

## 02-language-specialists (13, after removing 9 out-of-scope-language agents)
- [x] angular-architect.md
- [x] csharp-developer.md
- [x] django-developer.md
- [x] dotnet-core-expert.md
- [x] dotnet-framework-4.8-expert.md
- [x] expo-react-native-expert.md
- [x] fastapi-developer.md
- [x] javascript-pro.md
- [x] nextjs-developer.md
- [x] node-specialist.md
- [x] react-specialist.md
- [x] rust-engineer.md
- [x] sql-pro.md

## 03-infrastructure (13)
- [x] cloud-architect.md
- [x] deployment-engineer.md
- [x] devops-engineer.md
- [x] devops-incident-responder.md
- [x] docker-expert.md
- [x] incident-responder.md
- [x] kubernetes-specialist.md
- [x] network-engineer.md
- [x] platform-engineer.md
- [x] security-engineer.md
- [x] sre-engineer.md
- [x] terraform-engineer.md
- [x] terragrunt-expert.md

## 04-quality-security (12)
- [x] architect-reviewer.md
- [x] chaos-engineer.md
- [x] code-reviewer.md
- [x] compliance-auditor.md
- [x] debugger.md
- [x] error-detective.md
- [x] penetration-tester.md
- [x] performance-engineer.md
- [x] qa-expert.md
- [x] security-auditor.md
- [x] test-automator.md
- [x] ui-ux-tester.md

## 05-data-ai (13)
- [x] ai-engineer.md
- [x] data-analyst.md
- [x] data-engineer.md
- [x] data-scientist.md
- [x] database-optimizer.md
- [x] llm-architect.md
- [x] machine-learning-engineer.md
- [x] ml-engineer.md
- [x] mlops-engineer.md
- [x] nlp-engineer.md
- [x] postgres-pro.md
- [x] prompt-engineer.md
- [x] reinforcement-learning-engineer.md

## 06-developer-experience (12)
- [x] build-engineer.md
- [x] cli-developer.md
- [x] dependency-manager.md
- [x] documentation-engineer.md
- [x] dx-optimizer.md
- [x] git-workflow-manager.md
- [x] legacy-modernizer.md
- [x] mcp-developer.md
- [x] readme-generator.md
- [x] refactoring-specialist.md
- [x] slack-expert.md
- [x] tooling-engineer.md

## 07-specialized-domains (9, after removing 3 out-of-scope-language agents)
- [x] api-documenter.md
- [x] embedded-systems.md
- [x] fintech-engineer.md
- [x] healthcare-admin.md
- [x] iot-engineer.md
- [x] payment-integration.md
- [x] quant-analyst.md
- [x] risk-manager.md
- [x] seo-specialist.md

## 08-business-product (10, after removing 1 out-of-scope-language agent)
- [x] business-analyst.md
- [x] content-marketer.md
- [x] legal-advisor.md
- [x] license-engineer.md
- [x] product-manager.md
- [x] project-manager.md
- [x] sales-engineer.md
- [x] scrum-master.md
- [x] technical-writer.md
- [x] ux-researcher.md

## 09-meta-orchestration (9)
- [x] agent-installer.md
- [x] agent-organizer.md
- [x] codebase-orchestrator.md
- [x] context-manager.md
- [x] error-coordinator.md
- [x] knowledge-synthesizer.md
- [x] multi-agent-coordinator.md
- [x] performance-monitor.md
- [x] task-distributor.md

## 10-research-analysis (8)
- [x] competitive-analyst.md
- [x] data-researcher.md
- [x] market-researcher.md
- [x] project-idea-validator.md
- [x] research-analyst.md
- [x] scientific-literature-researcher.md
- [x] search-specialist.md
- [x] trend-analyst.md
