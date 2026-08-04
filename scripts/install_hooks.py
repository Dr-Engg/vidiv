#!/usr/bin/env python3
"""
Merges this repo's hooks/hooks.json into a target .claude/settings.json,
substituting ${CLAUDE_PLUGIN_ROOT} (correct only inside an installed
plugin) with the actual absolute path to the installed hooks/scripts
directory, since a standalone (non-plugin) install has no plugin root.

Used by install.ps1 / install.sh for the "raw files" install path. If
you install via the plugin marketplace instead
(/plugin marketplace add ... ; /plugin install vidiv-hooks), Claude Code
reads hooks/hooks.json directly and ${CLAUDE_PLUGIN_ROOT} resolves
correctly on its own -- you don't need this script for that path.

Usage:
  python scripts/install_hooks.py <source_hooks_json> <scripts_dir_placeholder_value> <target_settings_json>

  <scripts_dir_placeholder_value> replaces "${CLAUDE_PLUGIN_ROOT}/scripts"
  wholesale, e.g. "${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts" for a
  project install, or an absolute path like "/home/user/.claude/hooks/scripts"
  for a global install.

Merge behavior: additive and idempotent. For each event name, this
repo's matcher-groups are appended to any existing ones in the target
settings.json, skipping any matcher-group that's already present
byte-for-byte (so re-running the installer doesn't duplicate entries).
Every other key in settings.json is left untouched.

The substituted script path is double-quoted in the command, because
install paths routinely contain spaces (C:\\Users\\First Last\\...) and
an unquoted `node /path with space/hook.js` silently breaks every hook.
hooks.json ships its commands already quoted (the plugin install path
runs them verbatim, and ${CLAUDE_PLUGIN_ROOT} has the same spaces
problem), so the pattern below absorbs any quotes already around the
placeholder and re-emits exactly one pair rather than nesting them.
"""
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r'"?\$\{CLAUDE_PLUGIN_ROOT\}/scripts([^"\s]*)"?')


def substituted_hooks(source_path: Path, scripts_dir: str) -> dict:
    """hooks.json's "hooks" dict with every command's
    ${CLAUDE_PLUGIN_ROOT}/scripts/<file> replaced by the real path,
    quoted as a single shell token. Shared with uninstall_hooks.py so
    removal reconstructs exactly what installation added."""
    hooks = json.loads(source_path.read_text(encoding="utf-8"))["hooks"]
    for groups in hooks.values():
        for group in groups:
            for entry in group.get("hooks", []):
                if "command" in entry:
                    entry["command"] = PLACEHOLDER.sub(
                        lambda m: f'"{scripts_dir}{m.group(1)}"', entry["command"]
                    )
    return hooks


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 1

    source_path = Path(sys.argv[1])
    scripts_dir = sys.argv[2]
    target_path = Path(sys.argv[3])

    source_hooks = substituted_hooks(source_path, scripts_dir)

    if target_path.exists():
        settings = json.loads(target_path.read_text(encoding="utf-8"))
    else:
        settings = {}

    settings.setdefault("hooks", {})
    added = 0
    skipped = 0
    for event, groups in source_hooks.items():
        existing = settings["hooks"].setdefault(event, [])
        existing_serialized = {json.dumps(g, sort_keys=True) for g in existing}
        for group in groups:
            key = json.dumps(group, sort_keys=True)
            if key in existing_serialized:
                skipped += 1
                continue
            existing.append(group)
            existing_serialized.add(key)
            added += 1

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    print(f"Merged hooks into {target_path}: {added} matcher-group(s) added, {skipped} already present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
