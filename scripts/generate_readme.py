#!/usr/bin/env python3
"""
Regenerates the marker-delimited tables in README.md and each
agents/<category>/README.md from the actual files on disk.

Source of truth = the files themselves (agent/skill frontmatter, command
first lines) -- never hand-edit content between a
`<!-- BEGIN:X -->` / `<!-- END:X -->` pair, it will be overwritten.

Usage: python scripts/generate_readme.py [--check]
  --check   exit 1 if regenerating would change any file, without writing
            (useful in CI / pre-commit to catch stale READMEs)
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
COMMANDS_DIR = ROOT / "commands"
SKILLS_DIR = ROOT / "skills"
HOOKS_DIR = ROOT / "hooks"
MCP_DIR = ROOT / "mcp-configs"
RULES_DIR = ROOT / "rules"

CATEGORY_TITLES = {
    "01-core-development": "Core Development",
    "02-language-specialists": "Language Specialists",
    "03-infrastructure": "Infrastructure",
    "04-quality-security": "Quality & Security",
    "05-data-ai": "Data & AI",
    "06-developer-experience": "Developer Experience",
    "07-specialized-domains": "Specialized Domains",
    "08-business-product": "Business & Product",
    "09-meta-orchestration": "Meta & Orchestration",
    "10-research-analysis": "Research & Analysis",
}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
MARKER_RE = re.compile(
    r"(<!-- BEGIN:(?P<tag>[A-Z_]+) -->\n)(.*?)(\n?<!-- END:(?P=tag) -->)",
    re.DOTALL,
)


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


def first_content_line(text: str) -> str:
    text = FRONTMATTER_RE.sub("", text, count=1)
    for line in text.splitlines():
        line = line.strip().lstrip("#").strip()
        if line:
            return line
    return ""


def scan_agents():
    """-> {category: [(name, description, filename)]}, plus a flat name->[locations] map for dup detection."""
    categories = {}
    name_locations = {}
    for cat_dir in sorted(AGENTS_DIR.iterdir()):
        if not cat_dir.is_dir():
            continue
        entries = []
        for f in sorted(cat_dir.glob("*.md")):
            if f.name == "README.md":
                continue
            fm = parse_frontmatter(f.read_text(encoding="utf-8"))
            name = fm.get("name", f.stem)
            desc = fm.get("description", "")
            entries.append((name, desc, f.name))
            name_locations.setdefault(name, []).append(f"{cat_dir.name}/{f.name}")
        categories[cat_dir.name] = entries
    return categories, name_locations


def scan_commands():
    categories = {}
    for cat_dir in sorted(COMMANDS_DIR.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name.startswith("."):
            continue
        entries = []
        for f in sorted(cat_dir.glob("*.md")):
            desc = first_content_line(f.read_text(encoding="utf-8"))
            entries.append((f.stem, desc, f.name))
        categories[cat_dir.name] = entries
    return categories


def scan_skills():
    entries = []
    for d in sorted(SKILLS_DIR.iterdir()):
        skill_md = d / "SKILL.md"
        if not skill_md.exists():
            continue
        fm = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        entries.append((fm.get("name", d.name), fm.get("description", "")))
    return entries


def apply_markers(text: str, tag: str, new_body: str) -> str:
    pattern = re.compile(
        r"(<!-- BEGIN:" + tag + r" -->\n).*?(\n?<!-- END:" + tag + r" -->)",
        re.DOTALL,
    )
    if not pattern.search(text):
        return text
    return pattern.sub(lambda m: m.group(1) + new_body + m.group(2), text)


def render_agent_list(entries) -> str:
    parts = []
    for name, desc, filename in sorted(entries, key=lambda e: e[0].lower()):
        parts.append(f"### [**{name}**]({filename})\n{desc}\n")
    return "\n".join(parts) + "\n" if parts else "_No agents yet._\n"


def regenerate_category_readmes(categories):
    changed = []
    for cat_name, entries in categories.items():
        readme = AGENTS_DIR / cat_name / "README.md"
        if not readme.exists():
            continue
        original = readme.read_text(encoding="utf-8")
        updated = apply_markers(original, "AGENT_LIST", render_agent_list(entries))
        if updated != original:
            changed.append(readme)
            readme.write_text(updated, encoding="utf-8")
    return changed


def render_stats(agent_categories, command_categories, skills, mcp_count, rules_count, hooks_count) -> str:
    total_agents = sum(len(v) for v in agent_categories.values())
    total_commands = sum(len(v) for v in command_categories.values())
    lines = [
        f"- **{total_agents}** agents across **{len(agent_categories)}** categories",
        f"- **{total_commands}** commands across **{len(command_categories)}** categories",
        f"- **{len(skills)}** skills",
        f"- **{hooks_count}** hook scripts",
        f"- **{rules_count}** rules",
        f"- **{mcp_count}** MCP config bundles",
    ]
    return "\n".join(lines) + "\n"


def render_agent_categories_table(agent_categories) -> str:
    lines = ["| Category | Agents | Link |", "|---|---|---|"]
    for cat, entries in agent_categories.items():
        title = CATEGORY_TITLES.get(cat, cat.split("-", 1)[-1].replace("-", " ").title())
        lines.append(f"| {title} | {len(entries)} | [{cat}](agents/{cat}/README.md) |")
    return "\n".join(lines) + "\n"


def render_command_categories_table(command_categories) -> str:
    lines = ["| Category | Commands |", "|---|---|"]
    for cat, entries in command_categories.items():
        names = ", ".join(f"`/{cat}:{name}`" for name, _, _ in entries)
        lines.append(f"| {cat} | {names} |")
    return "\n".join(lines) + "\n"


def render_skills_table(skills) -> str:
    lines = ["| Skill | Description |", "|---|---|"]
    for name, desc in sorted(skills, key=lambda e: e[0].lower()):
        lines.append(f"| [{name}](skills/{name}/SKILL.md) | {desc} |")
    return "\n".join(lines) + "\n"


def main():
    check_only = "--check" in sys.argv

    agent_categories, name_locations = scan_agents()
    command_categories = scan_commands()
    skills = scan_skills()
    mcp_count = len(list(MCP_DIR.glob("*.json"))) if MCP_DIR.exists() else 0
    rules_count = len(list(RULES_DIR.glob("*.md"))) if RULES_DIR.exists() else 0
    hooks_scripts_dir = HOOKS_DIR / "scripts"
    hooks_count = (
        len([f for f in hooks_scripts_dir.iterdir() if f.is_file() and f.suffix in (".js", ".py")])
        if hooks_scripts_dir.exists() else 0
    )

    dupes = {n: locs for n, locs in name_locations.items() if len(locs) > 1}
    if dupes:
        print("WARNING: duplicate agent names found across categories:")
        for n, locs in dupes.items():
            print(f"  {n}: {', '.join(locs)}")

    changed_category_readmes = regenerate_category_readmes(agent_categories)

    root_readme = ROOT / "README.md"
    original = root_readme.read_text(encoding="utf-8")
    updated = original
    updated = apply_markers(updated, "STATS", render_stats(
        agent_categories, command_categories, skills, mcp_count, rules_count, hooks_count
    ))
    updated = apply_markers(updated, "AGENT_CATEGORIES", render_agent_categories_table(agent_categories))
    updated = apply_markers(updated, "COMMAND_CATEGORIES", render_command_categories_table(command_categories))
    updated = apply_markers(updated, "SKILLS_TABLE", render_skills_table(skills))

    root_changed = updated != original

    if check_only:
        if root_changed or changed_category_readmes:
            print("README(s) are stale. Run: python scripts/generate_readme.py")
            return 1
        print("All READMEs up to date.")
        return 0

    if root_changed:
        root_readme.write_text(updated, encoding="utf-8")
        print("updated: README.md")
    for p in changed_category_readmes:
        print(f"updated: {p.relative_to(ROOT)}")
    if not root_changed and not changed_category_readmes:
        print("No changes needed.")

    total_agents = sum(len(v) for v in agent_categories.values())
    total_commands = sum(len(v) for v in command_categories.values())
    print(f"\n{total_agents} agents, {total_commands} commands, {len(skills)} skills, "
          f"{hooks_count} hook scripts, {rules_count} rules, {mcp_count} MCP config bundles.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
