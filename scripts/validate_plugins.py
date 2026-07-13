#!/usr/bin/env python3
"""
Validates .claude-plugin/marketplace.json and every plugin.json in this
repo: each must be valid JSON, and every file/dir it references must
actually exist. Run after scripts/generate_plugins.py, or in CI to catch
drift between the manifests and the files on disk.

Usage: python scripts/validate_plugins.py
Exit code 0 = clean, 1 = problems found (printed to stderr).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return e


def main():
    errors = []

    marketplace_path = ROOT / ".claude-plugin" / "marketplace.json"
    marketplace = load_json(marketplace_path)
    if isinstance(marketplace, Exception):
        errors.append(f"{marketplace_path}: invalid JSON ({marketplace})")
        marketplace = {"plugins": []}

    for plugin in marketplace.get("plugins", []):
        src = ROOT / plugin["source"].lstrip("./")
        if not src.exists():
            errors.append(f"marketplace.json: source missing: {src}")
            continue
        plugin_json = src / ".claude-plugin" / "plugin.json"
        if not plugin_json.exists():
            errors.append(f"marketplace.json: {src} has no .claude-plugin/plugin.json")

    plugin_json_paths = sorted(ROOT.glob("**/.claude-plugin/plugin.json"))
    for p in plugin_json_paths:
        data = load_json(p)
        if isinstance(data, Exception):
            errors.append(f"{p}: invalid JSON ({data})")
            continue
        base_dir = p.parent.parent
        for key in ("agents", "commands", "skills"):
            for rel in data.get(key, []):
                if not (base_dir / rel).exists():
                    errors.append(f"{p}: {key} entry missing: {base_dir / rel}")
        hooks_rel = data.get("hooks")
        if hooks_rel and not (base_dir / hooks_rel).exists():
            errors.append(f"{p}: hooks entry missing: {base_dir / hooks_rel}")

    print(f"Checked {marketplace_path} and {len(plugin_json_paths)} plugin.json files.")
    if errors:
        print(f"\n{len(errors)} problem(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("All plugin manifests valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
