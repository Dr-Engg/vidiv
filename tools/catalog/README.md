# Catalog

Slash commands for searching, listing, and fetching agents, commands, and
skills bundled in this repo — without leaving your Claude Code session.

Unlike a remote-fetch catalog, this one assumes the repo (or its `agents/`,
`commands/`, `skills/` folders) is installed locally via `install.ps1` /
`install.sh`, so it searches local files directly — no network calls, no
cache invalidation to manage.

| Command | Purpose |
|---|---|
| `/catalog:search <query>` | Find agents/commands/skills by name, description, or category |
| `/catalog:list [type]` | List everything, or everything of one type (`agents`, `commands`, `skills`) |
| `/catalog:fetch <name>` | Print the full definition of a specific item |

Install: copy this folder to `~/.claude/commands/catalog/` (global) or
`.claude/commands/catalog/` (project), per the root `install.ps1`/`install.sh`.
