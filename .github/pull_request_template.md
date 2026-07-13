## What does this PR add/change?

<!-- e.g. "Adds a new agent for X", "Fixes a bug in hooks/scripts/Y.js", "Rewrites skills/Z" -->

## Type of change

- [ ] New agent/command/skill/hook/rule/template/MCP config
- [ ] Fix to existing content (bug, stale info, inaccurate claim)
- [ ] Repo tooling/CI change
- [ ] Other (describe above)

## Checklist

- [ ] If you added/removed/renamed anything under `agents/`, `commands/`, or `skills/`, I ran `python scripts/generate_readme.py` and committed the resulting diff.
- [ ] If you touched `agents/` or `skills/` frontmatter, `python scripts/validate_frontmatter.py` passes.
- [ ] If you touched a `plugin.json`/`marketplace.json`, `python scripts/validate_plugins.py` passes.
- [ ] If you touched `hooks/scripts/*.js`, `node --check <file>` passes (or `python -m py_compile` for `.py`).
- [ ] If you adapted content from another repo, I added an entry to `NOTICE.md`.
