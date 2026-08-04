#!/usr/bin/env python3
"""
Validates hooks/hooks.json and the install_hooks.py merge behavior:
- hooks.json is well-formed and every event name is one Claude Code
  actually recognizes
- every matcher group's "hooks" entries are {"type": "command", ...}
  with a "command" referencing an existing hooks/scripts/* file, whose
  path stays a single shell token once ${CLAUDE_PLUGIN_ROOT} expands
  (the plugin install runs these commands verbatim, and plugin roots
  contain spaces as readily as install paths do)
- install_hooks.py, run against a scratch settings.json, produces
  correct ${CLAUDE_PLUGIN_ROOT} substitution, and the substituted
  script path survives as a single shell token even when the install
  path contains spaces (the scratch path used here contains one on
  purpose -- an unquoted substitution broke every hook for install
  paths like "C:\\Users\\First Last\\...")
- re-running install_hooks.py against its own output is idempotent
  (no duplicate matcher groups), matching the documented merge behavior
- install_hooks.py leaves unrelated existing settings.json keys (and
  pre-existing hook entries) untouched
- uninstall_hooks.py reverses the merge exactly: an install -> uninstall
  round-trip restores the pre-install settings.json, and uninstalling
  from a settings.json that had no other hooks drops the empty "hooks"
  key rather than leaving it behind

This can't confirm hooks actually *fire* in a live Claude Code session --
scripts/verify_hooks_live.py does that with a real authenticated `claude`
CLI (run it locally after touching hooks/); this validator catches the
schema/merge regression class mechanically in CI instead.

Usage: python scripts/validate_hooks.py
Exit code 0 = clean, 1 = problems found (printed to stderr).
"""
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from install_hooks import substituted_hooks

ROOT = Path(__file__).resolve().parent.parent
HOOKS_JSON = ROOT / "hooks" / "hooks.json"
SCRIPTS_DIR = ROOT / "hooks" / "scripts"
INSTALL_HOOKS_PY = ROOT / "scripts" / "install_hooks.py"
UNINSTALL_HOOKS_PY = ROOT / "scripts" / "uninstall_hooks.py"

# Stand-in plugin root for the quoting check below; the space is the point.
PLUGIN_ROOT_WITH_SPACE = "/plugin root with spaces"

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
                # The plugin install path runs these commands verbatim --
                # ${CLAUDE_PLUGIN_ROOT} expands to the installed plugin
                # directory, which routinely contains spaces, so the path
                # must survive shell splitting as a single token here too.
                # (check_merge covers the same property for the separate
                # raw-files install path, which rewrites these commands.)
                # The check has to run against an *expanded* path: the bare
                # placeholder contains no space, so an unquoted command looks
                # like a single token until the plugin root is substituted in.
                expanded = command.replace("${CLAUDE_PLUGIN_ROOT}", PLUGIN_ROOT_WITH_SPACE)
                try:
                    tokens = shlex.split(expanded)
                except ValueError as exc:
                    errors.append(f"hooks.json: {event}: command is not valid shell syntax ({exc}): {command!r}")
                    continue
                script_tokens = [t for t in tokens if t.startswith(PLUGIN_ROOT_WITH_SPACE + "/scripts/")]
                if not script_tokens:
                    errors.append(
                        f"hooks.json: {event}: script path is not a single shell token "
                        f"(missing quoting around ${{CLAUDE_PLUGIN_ROOT}}?): {command!r}"
                    )
                    continue
                script_name = script_tokens[0].rsplit("/", 1)[-1]
                if not (SCRIPTS_DIR / script_name).exists():
                    errors.append(f"hooks.json: {event}: references missing script hooks/scripts/{script_name}")

    return events


def run_merge_script(script: Path, scripts_dir_value: str, target: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), str(HOOKS_JSON), scripts_dir_value, str(target)],
        capture_output=True,
        text=True,
    )


def check_merge(events: dict, errors: list):
    # The space in this path is itself a regression test: an unquoted
    # substitution produces commands like `node /absolute/scratch path/...`
    # that silently break every hook on install paths containing spaces.
    scripts_dir_value = "/absolute/scratch path/scripts"

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "settings.json"

        # Pre-populate with an unrelated key and one pre-existing hook entry,
        # to check both are preserved rather than clobbered.
        preexisting_group = {"matcher": "SomeOtherTool", "hooks": [{"type": "command", "command": "echo pre-existing"}]}
        target.write_text(
            json.dumps({"otherSetting": "keep-me", "hooks": {"PreToolUse": [preexisting_group]}}, indent=2),
            encoding="utf-8",
        )

        result = run_merge_script(INSTALL_HOOKS_PY, scripts_dir_value, target)
        if result.returncode != 0:
            errors.append(f"install_hooks.py exited {result.returncode} on first run: {result.stderr.strip()}")
            return

        merged = json.loads(target.read_text(encoding="utf-8"))

        if merged.get("otherSetting") != "keep-me":
            errors.append("install_hooks.py: unrelated existing settings.json key was not preserved")

        if preexisting_group not in merged.get("hooks", {}).get("PreToolUse", []):
            errors.append("install_hooks.py: pre-existing hook entry was dropped rather than preserved")

        expected = substituted_hooks(HOOKS_JSON, scripts_dir_value)
        for event, groups in expected.items():
            merged_groups = merged.get("hooks", {}).get(event, [])
            for group in groups:
                if group not in merged_groups:
                    errors.append(f"install_hooks.py: {event}: expected substituted group not found in merged output: {group}")
                for entry in group.get("hooks", []):
                    command = entry.get("command", "")
                    if "${CLAUDE_PLUGIN_ROOT}" in command:
                        errors.append(f"install_hooks.py: {event}: unsubstituted placeholder left in command: {command!r}")
                    if not any(t.startswith(scripts_dir_value + "/") for t in shlex.split(command)):
                        errors.append(
                            f"install_hooks.py: {event}: script path is not a single shell token "
                            f"(missing quoting around a path with spaces?): {command!r}"
                        )

        # Idempotency: running again against the already-merged file must not duplicate groups.
        result2 = run_merge_script(INSTALL_HOOKS_PY, scripts_dir_value, target)
        if result2.returncode != 0:
            errors.append(f"install_hooks.py exited {result2.returncode} on second run: {result2.stderr.strip()}")
            return

        merged_twice = json.loads(target.read_text(encoding="utf-8"))
        if merged_twice != merged:
            errors.append("install_hooks.py: re-running against its own output is not idempotent (settings.json changed on second run)")

        # Round-trip: uninstall must restore exactly the pre-install settings.
        result3 = run_merge_script(UNINSTALL_HOOKS_PY, scripts_dir_value, target)
        if result3.returncode != 0:
            errors.append(f"uninstall_hooks.py exited {result3.returncode}: {result3.stderr.strip()}")
            return

        restored = json.loads(target.read_text(encoding="utf-8"))
        original = {"otherSetting": "keep-me", "hooks": {"PreToolUse": [preexisting_group]}}
        if restored != original:
            errors.append("uninstall_hooks.py: install -> uninstall round-trip did not restore the pre-install settings.json")

        # Uninstalling from a settings.json that had no other hooks must
        # drop the empty "hooks" key rather than leave it behind.
        target2 = Path(tmp) / "settings-fresh.json"
        result4 = run_merge_script(INSTALL_HOOKS_PY, scripts_dir_value, target2)
        result5 = run_merge_script(UNINSTALL_HOOKS_PY, scripts_dir_value, target2)
        if result4.returncode != 0 or result5.returncode != 0:
            errors.append("install/uninstall_hooks.py failed on the fresh-settings round-trip")
            return
        restored2 = json.loads(target2.read_text(encoding="utf-8"))
        if restored2 != {}:
            errors.append(f"uninstall_hooks.py: fresh-install round-trip should leave empty settings, got: {restored2}")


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
    print(f"hooks.json schema valid ({len(events)} events), install/uninstall_hooks.py merge verified (substitution + idempotency + preservation of existing settings + uninstall round-trip).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
