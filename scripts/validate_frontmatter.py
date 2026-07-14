#!/usr/bin/env python3
"""
Validates frontmatter integrity across agents/ and skills/:
- every file has a `---`-delimited frontmatter block
- `name` matches the filename (agent .md stem, or skill folder name)
- `description` is non-empty
- agents additionally require a non-empty `tools` and a `model` field
  whose value is one of sonnet/opus/haiku/inherit (see CONTRIBUTING.md)
- no two agents share the same `name` across different categories

Run in CI to catch drift before it's merged.

Usage: python scripts/validate_frontmatter.py
Exit code 0 = clean, 1 = problems found (printed to stderr).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
VALID_MODELS = {"sonnet", "opus", "haiku", "inherit"}


def parse_frontmatter(text: str) -> dict:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    fields = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in fields:
            fields[key] = value
    return fields


def check_file(path: Path, expected_name: str, errors: list, name_locations: dict, require_agent_fields: bool = False):
    text = path.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    if not fm:
        errors.append(f"{path}: no frontmatter block")
        return
    name = fm.get("name", "")
    if name != expected_name:
        errors.append(f"{path}: name='{name}' does not match expected '{expected_name}'")
    if not fm.get("description", "").strip():
        errors.append(f"{path}: empty or missing description")
    if require_agent_fields:
        if not fm.get("tools", "").strip():
            errors.append(f"{path}: empty or missing tools")
        model = fm.get("model", "").strip()
        if not model:
            errors.append(f"{path}: empty or missing model")
        elif model not in VALID_MODELS:
            errors.append(f"{path}: model='{model}' is not one of {sorted(VALID_MODELS)}")
    name_locations.setdefault(name, []).append(str(path))


def main():
    errors = []
    name_locations = {}

    agents_dir = ROOT / "agents"
    agent_count = 0
    for cat_dir in sorted(agents_dir.iterdir()):
        if not cat_dir.is_dir():
            continue
        for f in sorted(cat_dir.glob("*.md")):
            if f.name == "README.md":
                continue
            agent_count += 1
            check_file(f, f.stem, errors, name_locations, require_agent_fields=True)

    dupes = {n: locs for n, locs in name_locations.items() if len(locs) > 1}
    for n, locs in dupes.items():
        errors.append(f"duplicate agent name '{n}' across: {', '.join(locs)}")

    skills_dir = ROOT / "skills"
    skill_count = 0
    for d in sorted(skills_dir.iterdir()):
        skill_md = d / "SKILL.md"
        if not skill_md.exists():
            continue
        skill_count += 1
        check_file(skill_md, d.name, errors, {})

    print(f"Checked {agent_count} agents and {skill_count} skills.")
    if errors:
        print(f"\n{len(errors)} problem(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("All frontmatter valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
