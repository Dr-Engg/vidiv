#!/usr/bin/env python3
"""
Regenerates .claude-plugin/marketplace.json and every plugin.json in this
repo from the files actually on disk. Each plugin source directory is
self-contained: it holds its own `.claude-plugin/plugin.json` plus the
content it bundles, so `/plugin install <name>` pulls in exactly that
directory.

These files are wholly derived (no hand-written prose to preserve), so
this script always overwrites them fully. Rerun after adding/removing
agents, commands, skills, hooks, rules, templates, mcp-configs, or contexts.

Usage: python scripts/generate_plugins.py [--check]
  --check   exit 1 if regenerating would change any manifest, without
            writing (useful in CI to catch a marketplace.json/plugin.json
            that's gone stale because generate_plugins.py wasn't rerun
            after adding/removing content)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
REPO_URL = "https://github.com/Dr-Engg/vidiv"
AUTHOR = {"name": "vidiv contributors", "url": REPO_URL}

PLANNED_WRITES = []

AGENT_CATEGORY_META = {
    "01-core-development": ("core-dev", "Core Development", ["backend", "frontend", "fullstack", "api", "mobile"]),
    "02-language-specialists": ("lang", "Language Specialists", ["python", "typescript", "golang", "rust", "java"]),
    "03-infrastructure": ("infra", "Infrastructure", ["devops", "docker", "kubernetes", "terraform", "cloud"]),
    "04-quality-security": ("qa-sec", "Quality & Security", ["testing", "security", "code-review", "qa"]),
    "05-data-ai": ("data-ai", "Data & AI", ["data", "ml", "ai", "analytics"]),
    "06-developer-experience": ("dev-exp", "Developer Experience", ["dx", "tooling", "cli", "docs"]),
    "07-specialized-domains": ("domains", "Specialized Domains", ["blockchain", "healthcare", "fintech", "iot"]),
    "08-business-product": ("biz", "Business & Product", ["product", "business", "growth", "analytics"]),
    "09-meta-orchestration": ("meta", "Meta & Orchestration", ["orchestration", "multi-agent", "coordination"]),
    "10-research-analysis": ("research", "Research & Analysis", ["research", "analysis", "reasoning"]),
}


def write_json(path: Path, data: dict):
    PLANNED_WRITES.append((path, data))


def base_manifest(name, description, version="1.0.0"):
    return {
        "name": name,
        "version": version,
        "description": description,
        "author": AUTHOR,
        "repository": REPO_URL,
        "license": "MIT",
    }


def main():
    marketplace_plugins = []

    # --- agent category plugins ---
    for cat_dir in sorted(AGENTS_DIR.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name not in AGENT_CATEGORY_META:
            continue
        slug, title, keywords = AGENT_CATEGORY_META[cat_dir.name]
        agent_files = sorted(f"./{f.name}" for f in cat_dir.glob("*.md") if f.name != "README.md")
        name = f"vidiv-{slug}"
        manifest = base_manifest(name, f"{title} agents ({len(agent_files)} total) from vidiv")
        manifest["agents"] = agent_files
        write_json(cat_dir / ".claude-plugin" / "plugin.json", manifest)
        marketplace_plugins.append({
            "name": name, "source": f"./agents/{cat_dir.name}",
            "description": manifest["description"], "version": manifest["version"],
            "category": "agents", "keywords": keywords,
        })

    # --- commands plugin ---
    commands_dir = ROOT / "commands"
    command_files = sorted(
        f"{f.parent.name}/{f.name}" for f in commands_dir.glob("*/*.md")
    )
    manifest = base_manifest("vidiv-commands", f"All slash commands ({len(command_files)} total)")
    manifest["commands"] = command_files
    write_json(commands_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "vidiv-commands", "source": "./commands",
        "description": manifest["description"], "version": "1.0.0",
        "category": "commands", "keywords": [],
    })

    # --- skills plugin ---
    skills_dir = ROOT / "skills"
    skill_names = sorted(d.name for d in skills_dir.iterdir() if (d / "SKILL.md").exists())
    manifest = base_manifest("vidiv-skills", f"All skills ({len(skill_names)} total)")
    manifest["skills"] = skill_names
    write_json(skills_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "vidiv-skills", "source": "./skills",
        "description": manifest["description"], "version": "1.0.0",
        "category": "skills", "keywords": [],
    })

    # --- hooks plugin ---
    hooks_dir = ROOT / "hooks"
    manifest = base_manifest("vidiv-hooks", "Lifecycle hooks (PreToolUse, PostToolUse, SessionStart, Stop, etc.)")
    manifest["hooks"] = "./hooks.json"
    write_json(hooks_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "vidiv-hooks", "source": "./hooks",
        "description": manifest["description"], "version": "1.0.0",
        "category": "hooks", "keywords": [],
    })

    # --- simple descriptive-only plugins: rules, templates, mcp-configs, contexts ---
    simple_dirs = [
        ("rules", "vidiv-rules", "Standalone coding rules to drop in .claude/rules/ or reference from CLAUDE.md"),
        ("templates", "vidiv-templates", "CLAUDE.md starter templates and project-scaffolding docs"),
        ("mcp-configs", "vidiv-mcp-configs", "Themed MCP server config bundles"),
        ("contexts", "vidiv-contexts", "Context/mode files (dev, review, research, debug, deploy)"),
    ]
    for dirname, name, desc in simple_dirs:
        d = ROOT / dirname
        if not d.exists():
            continue
        manifest = base_manifest(name, desc)
        write_json(d / ".claude-plugin" / "plugin.json", manifest)
        marketplace_plugins.append({
            "name": name, "source": f"./{dirname}",
            "description": desc, "version": "1.0.0",
            "category": "config", "keywords": [],
        })

    # --- catalog plugin ---
    catalog_dir = ROOT / "tools" / "catalog"
    if catalog_dir.exists():
        catalog_commands = sorted(f.name for f in catalog_dir.glob("*.md") if f.name != "README.md")
        manifest = base_manifest("vidiv-catalog", "In-session /catalog:search, /catalog:list, /catalog:fetch commands")
        manifest["commands"] = catalog_commands
        write_json(catalog_dir / ".claude-plugin" / "plugin.json", manifest)
        marketplace_plugins.append({
            "name": "vidiv-catalog", "source": "./tools/catalog",
            "description": manifest["description"], "version": "1.0.0",
            "category": "commands", "keywords": ["search", "discovery"],
        })

    marketplace = {
        "name": "vidiv",
        "owner": AUTHOR,
        "metadata": {
            "version": "1.0.0",
            "description": "Merged agents/commands/skills/hooks toolkit for Claude Code, combined from multiple community projects",
        },
        "plugins": marketplace_plugins,
    }
    write_json(ROOT / ".claude-plugin" / "marketplace.json", marketplace)

    check_only = "--check" in sys.argv
    if check_only:
        stale = []
        for path, data in PLANNED_WRITES:
            new_text = json.dumps(data, indent=2) + "\n"
            current_text = path.read_text(encoding="utf-8") if path.exists() else None
            if current_text != new_text:
                stale.append(path)
        if stale:
            print("Plugin manifests are stale. Run: python scripts/generate_plugins.py")
            for p in stale:
                print(f"  stale: {p.relative_to(ROOT)}")
            return 1
        print(f"All {len(PLANNED_WRITES)} plugin manifests up to date.")
        return 0

    for path, data in PLANNED_WRITES:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(PLANNED_WRITES)} plugin manifest(s), including marketplace.json with {len(marketplace_plugins)} plugins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
