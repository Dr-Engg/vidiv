# Contributing

This repo has no bots or CI-enforced version bumps (yet) — just a
generator script that keeps README tables in sync with the actual files.
After any change, run:

```bash
python scripts/generate_readme.py
```

and commit the result. `python scripts/generate_readme.py --check` exits
non-zero if a README is stale (useful in a pre-commit hook or CI, if you
add one later).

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
(`type`, `matcher`, `description`, `command`).

## Adding a rule, template, or MCP config

Drop a new `.md` (rules/templates) or `.json` (mcp-configs) file into the
matching folder — no registration step needed, they aren't tracked in the
generated tables.

## Style

- Kebab-case filenames.
- One clear purpose per file — don't bundle unrelated behavior into a
  single agent/command/skill.
- No self-promotional or vendor-pitch content — see `NOTICE.md` for why
  this repo doesn't import the upstream toolkit's big external-link
  tables.
- If you're adapting content from another repo, add an entry to
  `NOTICE.md` noting the source and its license.
