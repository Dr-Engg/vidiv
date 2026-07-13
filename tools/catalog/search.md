---
name: search
description: "Search this repo's bundled agents, commands, and skills. Use when the user wants to find, discover, or browse available agents/commands/skills by name, category, or capability."
---

# Catalog - Search

Find agents, commands, or skills by name, description, or category.

## Input: $ARGUMENTS

## Instructions

### Step 1: Locate the catalog root(s)

Check these locations in order and use whichever exist (there may be more
than one — search all that are present):

- `./agents`, `./commands`, `./skills` (repo checkout / project root)
- `.claude/agents`, `.claude/commands`, `.claude/skills` (project install)
- `~/.claude/agents`, `~/.claude/commands`, `~/.claude/skills` (global install)

### Step 2: Search

For each `.md` file under `agents/**` and `**/SKILL.md` under `skills/**`,
read the YAML frontmatter `name` and `description`. For `.md` files under
`commands/**` (no frontmatter), use the filename as the name and the first
non-empty line as the description.

Match `$ARGUMENTS` case-insensitively as a substring against: name,
description, and category (the containing folder name).

### Step 3: Format results

```
## Results for "kubernetes"

| Type | Name | Category | Description |
|------|------|----------|--------------|
| agent | kubernetes-specialist | 03-infrastructure | Container orchestration master |
| agent | devops-engineer | 03-infrastructure | CI/CD and automation expert |

→ use `/catalog:fetch <name>` to see the full definition
```

### Step 4: Handle edge cases

- **No results**: suggest related terms or run `/catalog:list`.
- **Too many results**: ask the user to narrow the query (e.g. by type or category).
- **Query matches a category name**: show every item in that category.
