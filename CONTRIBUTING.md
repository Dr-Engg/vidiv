# Contributing

This repo has two generator scripts that keep derived files in sync with
the actual content on disk. After adding, removing, or renaming an agent,
command, skill, hook, rule, template, mcp-config, or context, run both:

```bash
python scripts/generate_readme.py
python scripts/generate_plugins.py
```

and commit the result. Both support `--check`, which exits non-zero
without writing if regenerating would change anything — this is what CI
runs, so a PR that adds content without rerunning these will fail CI
rather than silently shipping a stale README or plugin manifest.

## Adding an agent

1. Pick the right category under `agents/<NN-category>/`.
2. Add `<name>.md` with frontmatter:
   ```yaml
   ---
   name: kebab-case-name
   description: One or two sentences describing when to invoke this agent.
   tools: Read, Write, Edit, Bash, Glob, Grep
   model: sonnet   # or opus / haiku / inherit
   ---
   ```
   followed by the persona/instructions body.
3. Run the generator — it adds the agent to that category's README
   automatically. It also warns if the name collides with an agent in
   another category.

## Adding a command

Add `commands/<category>/<name>.md` (create the category folder if new).
No frontmatter needed — the first line becomes its one-line description
in the generated tables. It'll be invoked as `/<category>:<name>`.

## Adding a skill

Add `skills/<name>/SKILL.md` with frontmatter:

```yaml
---
name: kebab-case-name
description: What this skill does and when to use it.
---
```

## Adding a hook

Add the script to `hooks/scripts/`, then add an entry to `hooks/hooks.json`
(`type`, `matcher`, `description`, `command`). Run
`python scripts/validate_hooks.py` before committing — it's what CI runs,
and it catches a mistyped event name or a `command` pointing at a script
that doesn't exist in `hooks/scripts/`. If you have an authenticated
`claude` CLI, also run `python scripts/verify_hooks_live.py` — it
installs the hooks into a scratch project and proves they fire in a real
headless session (CI can't do this part; see `hooks/README.md`).

## Adding a rule, template, or MCP config

Drop a new `.md` (rules/templates) or `.json` (mcp-configs) file into the
matching folder — no registration step needed, they aren't tracked in the
generated tables.

For MCP configs specifically: only reference packages that actually
exist — check with `python scripts/check_freshness.py`, which verifies
every npm/PyPI package and GitHub reference in the repo against the live
registries. A scheduled workflow (`freshness.yml`) re-runs it monthly to
catch references that rot after merging.

## Style

- Kebab-case filenames.
- One clear purpose per file — don't bundle unrelated behavior into a
  single agent/command/skill.
- No self-promotional or vendor-pitch content — see `NOTICE.md` for why
  this repo doesn't import the upstream toolkit's big external-link
  tables.
- If you're adapting content from another repo, add an entry to
  `NOTICE.md` noting the source and its license.
