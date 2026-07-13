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
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
REPO_URL = "https://github.com/<you>/claude-code-arsenal"  # update after publishing
AUTHOR = {"name": "Claude Code Arsenal contributors", "url": REPO_URL}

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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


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
        name = f"arsenal-{slug}"
        manifest = base_manifest(name, f"{title} agents ({len(agent_files)} total) from Claude Code Arsenal")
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
    manifest = base_manifest("arsenal-commands", f"All slash commands ({len(command_files)} total)")
    manifest["commands"] = command_files
    write_json(commands_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "arsenal-commands", "source": "./commands",
        "description": manifest["description"], "version": "1.0.0",
        "category": "commands", "keywords": [],
    })

    # --- skills plugin ---
    skills_dir = ROOT / "skills"
    skill_names = sorted(d.name for d in skills_dir.iterdir() if (d / "SKILL.md").exists())
    manifest = base_manifest("arsenal-skills", f"All skills ({len(skill_names)} total)")
    manifest["skills"] = skill_names
    write_json(skills_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "arsenal-skills", "source": "./skills",
        "description": manifest["description"], "version": "1.0.0",
        "category": "skills", "keywords": [],
    })

    # --- hooks plugin ---
    hooks_dir = ROOT / "hooks"
    manifest = base_manifest("arsenal-hooks", "Lifecycle hooks (PreToolUse, PostToolUse, SessionStart, Stop, etc.)")
    manifest["hooks"] = "./hooks.json"
    write_json(hooks_dir / ".claude-plugin" / "plugin.json", manifest)
    marketplace_plugins.append({
        "name": "arsenal-hooks", "source": "./hooks",
        "description": manifest["description"], "version": "1.0.0",
        "category": "hooks", "keywords": [],
    })

    # --- simple descriptive-only plugins: rules, templates, mcp-configs, contexts ---
    simple_dirs = [
        ("rules", "arsenal-rules", "Standalone coding rules to drop in .claude/rules/ or reference from CLAUDE.md"),
        ("templates", "arsenal-templates", "CLAUDE.md starter templates and project-scaffolding docs"),
        ("mcp-configs", "arsenal-mcp-configs", "Themed MCP server config bundles"),
        ("contexts", "arsenal-contexts", "Context/mode files (dev, review, research, debug, deploy)"),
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
        manifest = base_manifest("arsenal-catalog", "In-session /catalog:search, /catalog:list, /catalog:fetch commands")
        manifest["commands"] = catalog_commands
        write_json(catalog_dir / ".claude-plugin" / "plugin.json", manifest)
        marketplace_plugins.append({
            "name": "arsenal-catalog", "source": "./tools/catalog",
            "description": manifest["description"], "version": "1.0.0",
            "category": "commands", "keywords": ["search", "discovery"],
        })

    marketplace = {
        "name": "claude-code-arsenal",
        "owner": AUTHOR,
        "metadata": {
            "version": "1.0.0",
            "description": "Merged agents/commands/skills/hooks toolkit for Claude Code, combined from multiple community projects",
        },
        "plugins": marketplace_plugins,
    }
    write_json(ROOT / ".claude-plugin" / "marketplace.json", marketplace)
    print(f"wrote marketplace.json with {len(marketplace_plugins)} plugins")


if __name__ == "__main__":
    main()
