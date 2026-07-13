# Hooks

`hooks.json` here is written in the schema Claude Code expects **inside an
installed plugin** (`{"hooks": {"<Event>": [{"matcher": ..., "hooks": [...]}]}}`,
using `${CLAUDE_PLUGIN_ROOT}` to reference bundled scripts). If you install
this repo via the plugin marketplace (`/plugin install vidiv-hooks`),
Claude Code reads this file directly and it just works.

If you instead use `install.ps1`/`install.sh` (the raw-file path), note
that **Claude Code does not read a standalone `.claude/hooks.json`** —
hooks must live under the `"hooks"` key in `.claude/settings.json`. The
installers handle this automatically via `scripts/install_hooks.py`,
which substitutes `${CLAUDE_PLUGIN_ROOT}` for the real installed scripts
path and merges the result into `settings.json` (additively — safe to
re-run, and it won't touch your other settings).

## A few hooks intentionally maintain cross-project state

`session-start.js`/`session-end.js` and `learning-log.js` read/write to
fixed locations under the user's home directory (`~/.claude/session-context.json`,
`~/.claude/learnings/<date>.json`) rather than staying scoped to whichever
project they're installed in — this is by design (session continuity and
a daily learning log meant to span all your projects), but worth knowing
if you only expected project-local effects from a project-scoped install.

## Verified against a real session

This hooks.json schema and the installer's settings.json merge were
verified by actually installing into a scratch project and running a
real `claude` session with `--debug hooks`, confirming SessionStart,
UserPromptSubmit, PreToolUse, Stop, and SessionEnd hooks all fire
correctly end-to-end — not just checked for syntax validity.
