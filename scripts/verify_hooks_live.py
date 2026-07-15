#!/usr/bin/env python3
"""
Proves this repo's hooks work inside a real Claude Code session,
end-to-end: installs hooks/hooks.json into a scratch project via
install_hooks.py (the same path install.sh/install.ps1 use), adds one
canary hook per print-mode-reachable event that appends the event name
to a marker file, then runs a real headless `claude -p` session there.

Asserts, from evidence a debug-output format change can't fake:
  1. every canary event landed in the marker file — hooks installed via
     this repo's settings.json merge really fire
  2. the session output contains no "<hook> failed" warnings — none of
     the repo's own hook scripts crashed when Claude Code executed them
  3. the model's reply came back — hooks didn't break the session

This is the check that caught install_hooks.py's unquoted-path bug
(hooks silently broken for any install path containing a space), which
the one-time manual verification had missed.

Requires an authenticated `claude` CLI on PATH, so it runs locally, not
in CI (scripts/validate_hooks.py covers the schema/merge regression
class there). Run after changing hooks/hooks.json, hooks/scripts/, or
install/uninstall_hooks.py:

  python scripts/verify_hooks_live.py

Costs one very short model turn. Side effect (by design, documented in
hooks/README.md): session-start/session-end/learning-log maintain
cross-project state under ~/.claude/, so a run leaves an entry for the
scratch path there.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Events a headless `claude -p` turn fires. PreToolUse/PostToolUse need
# tool calls, PreCompact needs a long session, Notification needs a
# permission prompt — a plain print-mode turn exercises none of those.
PRINT_MODE_EVENTS = ["SessionStart", "UserPromptSubmit", "Stop", "SessionEnd"]

CANARY_JS = """\
const fs = require("fs");
const path = require("path");
fs.appendFileSync(path.join(__dirname, "fired.log"), process.argv[2] + "\\n");
"""


def main():
    claude = shutil.which("claude")
    if not claude:
        print("FAIL: no `claude` CLI on PATH — this check needs a real, authenticated CLI.")
        return 1

    scratch = Path(tempfile.mkdtemp(prefix="vidiv-hooks-live-"))
    try:
        settings_path = scratch / ".claude" / "settings.json"
        merge = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "install_hooks.py"),
             str(REPO_ROOT / "hooks" / "hooks.json"),
             (REPO_ROOT / "hooks" / "scripts").as_posix(),
             str(settings_path)],
            capture_output=True, text=True)
        print(merge.stdout.strip())
        if merge.returncode != 0:
            print(f"FAIL: install_hooks.py exited {merge.returncode}: {merge.stderr.strip()}")
            return 1

        canary = scratch / "canary.js"
        canary.write_text(CANARY_JS, encoding="utf-8")
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        for event in PRINT_MODE_EVENTS:
            settings["hooks"].setdefault(event, []).append(
                {"hooks": [{"type": "command",
                            "command": f'node "{canary.as_posix()}" {event}'}]})
        settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")

        env = dict(os.environ, NO_COLOR="1", FORCE_COLOR="0")
        cmd = [claude, "-p", "Reply with exactly: HOOKS-LIVE-OK", "--model", "haiku"]
        # npm shims on Windows are .cmd files CreateProcess can't exec directly
        if claude.lower().endswith((".cmd", ".bat")):
            cmd = ["cmd", "/c"] + cmd
        run = subprocess.run(cmd, cwd=scratch, env=env,
                             capture_output=True, text=True, timeout=300)
        output = run.stdout + run.stderr

        failures = []
        if run.returncode != 0:
            failures.append(f"claude session exited {run.returncode} — hooks may have broken the session")
        if "HOOKS-LIVE-OK" not in run.stdout:
            failures.append("model reply missing — session did not complete normally")

        fired_log = scratch / "fired.log"
        fired = set(fired_log.read_text(encoding="utf-8").split()) if fired_log.exists() else set()
        for event in PRINT_MODE_EVENTS:
            if event in fired:
                print(f"OK   {event}: canary hook fired")
            else:
                print(f"FAIL {event}: canary hook did not fire")
                failures.append(f"{event} hooks did not fire in the live session")

        crashed = re.findall(r".*hook \[.*\] failed.*", output)
        if crashed:
            print(f"FAIL {len(crashed)} repo hook script(s) crashed when executed:")
            for line in crashed:
                print(f"     {line.strip()}")
            failures.append("repo hook script(s) reported as failed by Claude Code")
        else:
            print("OK   no repo hook reported as failed by Claude Code")

        if failures:
            print(f"\n{len(failures)} problem(s):")
            for f in failures:
                print(f"  - {f}")
            print("\n--- last 40 lines of session output ---")
            print("\n".join(output.splitlines()[-40:]))
            return 1
        print("\nAll print-mode-reachable hooks fired in a real session, with no hook failures.")
        return 0
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
