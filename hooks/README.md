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

## Verified against a real session — scripted and re-runnable

`scripts/verify_hooks_live.py` installs this hooks.json into a scratch
project via `install_hooks.py` (the exact path the installers use) and
runs a real headless `claude -p` session there, asserting that every
print-mode-reachable event's hooks actually fire (SessionStart,
UserPromptSubmit, Stop, SessionEnd — via canary hooks that leave disk
evidence) and that none of this repo's hook scripts crash when Claude
Code executes them. Run it locally after touching `hooks.json`,
`hooks/scripts/`, or the install/uninstall scripts; it needs an
authenticated `claude` CLI, which is why it isn't in CI. Last verified:
2026-07-15, Claude Code 2.1.210, Windows.

This check earns its keep: on its first run it caught a real installer
bug the previous one-time manual verification had missed —
`install_hooks.py` substituted the scripts path into hook commands
unquoted, which silently broke *every* hook for install paths containing
a space (e.g. `C:\Users\First Last\...`). The path is now quoted, and
`scripts/validate_hooks.py` uses a space-containing scratch path so the
regression class stays covered in CI.

What CI re-checks on every push/PR, via `scripts/validate_hooks.py`, is
the mechanical regression class: every event name in `hooks.json` is one
Claude Code recognizes, every `command` references a script that exists
in `hooks/scripts/`, and `install_hooks.py`'s merge into `settings.json`
— substitution (including the quoting above), idempotency, and
preservation of unrelated existing settings — behaves as documented. It
also verifies the reverse direction: `scripts/uninstall_hooks.py` (used
by `uninstall.sh`/`uninstall.ps1`) removes exactly the matcher-groups
the installer added, so an install → uninstall round-trip restores your
prior `settings.json`. (One consequence of the quoting fix: an install
made with a pre-fix version won't byte-match what the current
uninstaller reconstructs — re-run the installer once before
uninstalling, or remove the old entries by hand.)
