# Security Policy

## Why this matters here

Most of this repo is markdown (agent/command/skill prompts), but
`hooks/scripts/*.js` and `hooks/scripts/smart-approve.py` are real
executable code that runs automatically on a user's machine via Claude
Code's hook system (`hooks/hooks.json`). A vulnerability there has a much
higher blast radius than a wrong doc line — treat reports about `hooks/`
as higher priority.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Instead:

1. Open a private report via GitHub's "Report a vulnerability" button
   under this repo's Security tab, or
2. If that's unavailable, open an issue titled only "Security: private
   report requested" with no details, and the maintainer will follow up
   for a private channel.

Include: the affected file/path, what an attacker could do with it
(e.g. arbitrary code execution via a crafted repo, secret exfiltration,
prompt injection into an agent), and, if possible, a minimal reproduction.

## Scope

In scope: `hooks/scripts/`, `scripts/`, `tools/catalog/`, and anything in
`agents/`/`commands/`/`skills/` that could cause an LLM to take an unsafe
action if followed literally (e.g. instructions to pipe a script from the
internet into a shell).

Out of scope: vulnerabilities in third-party tools this repo merely
references (report those upstream instead).

## Supported versions

This repo doesn't use version tags for security-fix backporting — fixes
land on `master` and are expected to be picked up on next install/update.

## Automated scanning

`.github/workflows/codeql.yml` runs CodeQL on every push, with findings
uploaded to this repo's Security tab (available since the repo went
public on 2026-07-15 — code scanning is free for public repos).
`master` is protected: force pushes and deletions are blocked, and the
CI validation job is a required status check. A scheduled workflow
(`freshness.yml`) additionally re-verifies monthly that every external
package and action reference this repo asserts still resolves on its
registry.
