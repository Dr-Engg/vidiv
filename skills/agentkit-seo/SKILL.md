---
name: agentkit-seo
description: Route broad or ambiguous AgentKit SEO work to the right module while keeping context scoped. Use when a request spans multiple surfaces, asks for overall digital-presence strategy, involves provider or install architecture, needs agent-context planning, or the correct platform skill is unclear.
user-invocable: true
argument: The specific SEO optimization task or platform to focus on (e.g., GitHub, LinkedIn, CV, etc.)
---

# AgentKit SEO

## Overview

This skill is the orchestrator for the AgentKit SEO repository. It doesn't do platform-specific work itself — its job is to pick the right module skill for the request, avoid loading platform rules that don't apply, and sequence cross-platform work in a sensible order.

That routing job is a **Strategy** pattern applied to skills instead of code: each platform module (LinkedIn, GitHub, CV/ATS, web portfolio, X/Twitter, agent-context) is an interchangeable implementation of "optimize this surface," and this skill's only responsibility is selecting the right one for the request without the caller needing to know the platform-specific rules in advance. Swapping which module handles a request never changes how the request is made — that's what makes it a Strategy selection rather than a hardcoded branch per platform.

## Routing workflow

1. Identify the target surface from the request.
2. Load only the matching module skill unless the user explicitly asks for a cross-platform pass.
3. If the request spans multiple surfaces, start with `agentkit-seo-agent-context-optimization` first — the factual source of truth needs to be stable before any platform output gets rewritten from it.
4. If the request is actually about the skill system's mechanics rather than SEO content, consult the main repository documentation instead of guessing.

For broad requests with no clear surface, pick a default module by intent:

- Active applications or job-description tailoring → `agentkit-seo-cv-ats`
- Recruiter discovery or profile search → `agentkit-seo-linkedin`
- Proof-of-work, repositories, or developer credibility → `agentkit-seo-github` or `agentkit-seo-web-portfolio`, depending on which asset was actually supplied
- Audience building, posting strategy, or public conversation loops → `agentkit-seo-x-twitter`
- Conflicting, scattered, or cross-platform facts → `agentkit-seo-agent-context-optimization` first, before touching any platform output

## Token discipline

- Route to exactly one module by default — loading every platform skill "just in case" defeats the point of having modules.
- Load the agent-context file before platform references only when facts, consistency, or cross-surface rewriting are actually in question.
- Prefer inspecting a public URL, running a local search, or asking for a compact pasted section over asking the user to dump every asset into the prompt.
- Summarize whatever inputs you already inspected and ask only for the smallest missing input set — not a full intake questionnaire.
- Don't expand into explaining the routing logic itself unless the user asks why a particular module was chosen.

## Intake workflow

- If the user already has an agent-context file, ask for (or use) its explicit path before rewriting any platform asset from scratch.
- If the task spans multiple surfaces, or the facts on hand are scattered across platforms, recommend creating or repairing the agent-context file first — rewriting platform output against inconsistent source facts just propagates the inconsistency.
- Don't block a narrow one-off edit on producing a full context file when the material already supplied is sufficient.
- For public URLs: fetch or inspect the material directly when tools allow it, and cite which source was used.
- For private or login-gated surfaces: ask for pasted section text, a screenshot, an export, or a local file — don't guess at content behind a login wall.
- If critical facts are still missing after checking available sources, ask only for the minimum additional input needed to proceed.

## Module map

- LinkedIn work → `agentkit-seo-linkedin`
- GitHub work → `agentkit-seo-github`
- CV or ATS work → `agentkit-seo-cv-ats`
- Web portfolio work → `agentkit-seo-web-portfolio`
- X or Twitter work → `agentkit-seo-x-twitter`
- Personal source-of-truth context work → `agentkit-seo-agent-context-optimization`

## More Information

- **Main Repository**: [https://github.com/agentkit-seo/agentkit-seo](https://github.com/agentkit-seo/agentkit-seo)
- **Documentation**: [https://agentkit-seo.github.io/](https://agentkit-seo.github.io/)
- **Modules**: specialized logic for GitHub, LinkedIn, CV/ATS, portfolios, and X/Twitter, each following the module map above.
