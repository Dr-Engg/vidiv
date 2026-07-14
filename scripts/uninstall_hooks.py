#!/usr/bin/env python3
"""
Reverses scripts/install_hooks.py: removes this repo's matcher-groups
from a target .claude/settings.json, leaving any user-added hooks and
every other settings key untouched.

Used by uninstall.ps1 / uninstall.sh for the "raw files" install path.
Plugin installs don't need this -- uninstalling the plugin removes its
hooks.json with it.

Usage:
  python scripts/uninstall_hooks.py <source_hooks_json> <scripts_dir_placeholder_value> <target_settings_json>

Pass the same <scripts_dir_placeholder_value> that was used at install
time (the uninstallers compute it exactly the way the installers do),
so the matcher-groups to remove can be reconstructed byte-for-byte.

Removal behavior: exact and conservative. Only matcher-groups identical
to what install_hooks.py would have added are removed; an event left
with no matcher-groups is dropped, and the "hooks" key itself is dropped
if it ends up empty. If the target settings.json doesn't exist, or none
of this repo's groups are present in it, the file is left untouched.
"""
import json
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 1

    source_path = Path(sys.argv[1])
    scripts_dir = sys.argv[2]
    target_path = Path(sys.argv[3])

    if not target_path.exists():
        print(f"{target_path} does not exist -- nothing to uninstall.")
        return 0

    source_text = source_path.read_text(encoding="utf-8")
    source_text = source_text.replace("${CLAUDE_PLUGIN_ROOT}/scripts", scripts_dir)
    source_hooks = json.loads(source_text)["hooks"]

    settings = json.loads(target_path.read_text(encoding="utf-8"))
    hooks = settings.get("hooks", {})

    removed = 0
    for event, groups in source_hooks.items():
        existing = hooks.get(event)
        if not existing:
            continue
        to_remove = {json.dumps(g, sort_keys=True) for g in groups}
        kept = [g for g in existing if json.dumps(g, sort_keys=True) not in to_remove]
        removed += len(existing) - len(kept)
        if kept:
            hooks[event] = kept
        else:
            del hooks[event]

    if removed == 0:
        print(f"No vidiv hook entries found in {target_path} -- left unchanged.")
        return 0

    if "hooks" in settings and not settings["hooks"]:
        del settings["hooks"]

    target_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    print(f"Removed {removed} matcher-group(s) from {target_path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
