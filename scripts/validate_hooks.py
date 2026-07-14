#!/usr/bin/env python3
"""
Validates hooks/hooks.json and the install_hooks.py merge behavior:
- hooks.json is well-formed and every event name is one Claude Code
  actually recognizes
- every matcher group's "hooks" entries are {"type": "command", ...}
  with a "command" referencing an existing hooks/scripts/* file
- install_hooks.py, run against a scratch settings.json, produces
  correct ${CLAUDE_PLUGIN_ROOT} substitution
- re-running install_hooks.py against its own output is idempotent
  (no duplicate matcher groups), matching the documented merge behavior
- install_hooks.py leaves unrelated existing settings.json keys (and
  pre-existing hook entries) untouched

This can't confirm hooks actually *fire* in a live Claude Code session
(see hooks/README.md's "Verified against a real session" section, which
documents that as a one-time manual check) -- it catches schema/merge
regressions mechanically instead, without needing an authenticated
`claude` CLI in CI.

Usage: python scripts/validate_hooks.py
Exit code 0 = clean, 1 = problems found (printed to stderr).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS_JSON = ROOT / "hooks" / "hooks.json"
SCRIPTS_DIR = ROOT / "hooks" / "scripts"
INSTALL_HOOKS_PY = ROOT / "scripts" / "install_hooks.py"

VALID_EVENTS = {
    "PreToolUse",
    "PostToolUse",
    "Notification",
    "UserPromptSubmit",
    "Stop",
    "SubagentStop",
    "PreCompact",
    "SessionStart",
    "SessionEnd",
}


def check_schema(errors: list) -> dict:
    source = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    events = source.get("hooks", {})

    for event, groups in events.items():
        if event not in VALID_EVENTS:
            errors.append(f"hooks.json: unrecognized event name '{event}'")
        for group in groups:
            for entry in group.get("hooks", []):
                if entry.get("type") != "command":
                    errors.append(f"hooks.json: {event}: hook entry has non-command type {entry.get('type')!r}")
                    continue
                command = entry.get("command", "")
                if "${CLAUDE_PLUGIN_ROOT}/scripts/" not in command:
                    errors.append(f"hooks.json: {event}: command does not reference a scripts/ file: {command!r}")
                    continue
                script_name = command.rsplit("/", 1)[-1]
                if not (SCRIPTS_DIR / script_name).exists():
                    errors.append(f"hooks.json: {event}: references missing script hooks/scripts/{script_name}")

    return events


def run_install_hooks(scripts_dir_value: str, target: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(INSTALL_HOOKS_PY), str(HOOKS_JSON), scripts_dir_value, str(target)],
        capture_output=True,
        text=True,
    )


def check_merge(events: dict, errors: list):
    scripts_dir_value = "/absolute/scratch/path/scripts"

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "settings.json"

        # Pre-populate with an unrelated key and one pre-existing hook entry,
        # to check both are preserved rather than clobbered.
        preexisting_group = {"matcher": "SomeOtherTool", "hooks": [{"type": "command", "command": "echo pre-existing"}]}
        target.write_text(
            json.dumps({"otherSetting": "keep-me", "hooks": {"PreToolUse": [preexisting_group]}}, indent=2),
            encoding="utf-8",
        )

        result = run_install_hooks(scripts_dir_value, target)
        if result.returncode != 0:
            errors.append(f"install_hooks.py exited {result.returncode} on first run: {result.stderr.strip()}")
            return

        merged = json.loads(target.read_text(encoding="utf-8"))

        if merged.get("otherSetting") != "keep-me":
            errors.append("install_hooks.py: unrelated existing settings.json key was not preserved")

        if preexisting_group not in merged.get("hooks", {}).get("PreToolUse", []):
            errors.append("install_hooks.py: pre-existing hook entry was dropped rather than preserved")

        for event, groups in events.items():
            merged_groups = merged.get("hooks", {}).get(event, [])
            for group in groups:
                substituted = json.loads(
                    json.dumps(group).replace("${CLAUDE_PLUGIN_ROOT}/scripts", scripts_dir_value)
                )
                if substituted not in merged_groups:
                    errors.append(f"install_hooks.py: {event}: expected substituted group not found in merged output: {substituted}")
                for entry in substituted.get("hooks", []):
                    if "${CLAUDE_PLUGIN_ROOT}" in entry.get("command", ""):
                        errors.append(f"install_hooks.py: {event}: unsubstituted placeholder left in command: {entry['command']!r}")

        # Idempotency: running again against the already-merged file must not duplicate groups.
        result2 = run_install_hooks(scripts_dir_value, target)
        if result2.returncode != 0:
            errors.append(f"install_hooks.py exited {result2.returncode} on second run: {result2.stderr.strip()}")
            return

        merged_twice = json.loads(target.read_text(encoding="utf-8"))
        if merged_twice != merged:
            errors.append("install_hooks.py: re-running against its own output is not idempotent (settings.json changed on second run)")


def main():
    errors = []
    events = check_schema(errors)
    if not errors:
        check_merge(events, errors)

    if errors:
        print(f"{len(errors)} problem(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"hooks.json schema valid ({len(events)} events), install_hooks.py merge verified (substitution + idempotency + preservation of existing settings).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
