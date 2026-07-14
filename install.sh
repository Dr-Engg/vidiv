#!/usr/bin/env bash
# vidiv installer (macOS/Linux)
# Usage: ./install.sh              interactive
#        ./install.sh --dry-run    list what would happen, no copying, no prompts
set -euo pipefail

DRY_RUN=false
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=true
fi

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"

prompt_yn() {
  local prompt="$1" default="${2:-n}" reply
  if [[ "$DRY_RUN" == true ]]; then
    return 0
  fi
  if [[ "$default" == "y" ]]; then
    read -rp "$prompt [Y/n]: " reply; reply="${reply:-y}"
  else
    read -rp "$prompt [y/N]: " reply; reply="${reply:-n}"
  fi
  [[ "$reply" =~ ^[Yy]$ ]]
}

echo ""
echo "========================================"
echo "  vidiv Installer"
echo "========================================"
echo ""

if [[ "$DRY_RUN" == true ]]; then
  CLAUDE_DIR="$HOME/.claude"
  echo "[dry-run] target would default to: $CLAUDE_DIR"
else
  echo "1) Global  (~/.claude)"
  echo "2) Project (./.claude)"
  read -rp "Install target [1/2]: " target_choice
  if [[ "$target_choice" == "2" ]]; then
    CLAUDE_DIR="$(pwd)/.claude"
  else
    CLAUDE_DIR="$HOME/.claude"
  fi
fi
echo "Target: $CLAUDE_DIR"
if [[ "$DRY_RUN" != true ]]; then
  mkdir -p "$CLAUDE_DIR"
fi
echo ""

copy_tree() {
  local src="$1" dest="$2" label="$3"
  if [[ ! -d "$src" ]]; then return; fi
  if [[ "$DRY_RUN" == true ]]; then
    local count
    count=$(find "$src" -type f | wc -l | tr -d ' ')
    echo "[dry-run] would install $label ($count files) -> $dest"
    return
  fi
  mkdir -p "$dest"
  cp -r "$src/." "$dest/"
  echo "Installed $label -> $dest"
}

count_files() {
  # counts *.md files directly under each immediate subdir of $1, skipping README.md
  find "$1" -mindepth 2 -maxdepth 2 -name '*.md' ! -name 'README.md' 2>/dev/null | wc -l | tr -d ' '
}

count_dirs() {
  find "$1" -mindepth 1 -maxdepth 1 -type d ! -name '.*' 2>/dev/null | wc -l | tr -d ' '
}

AGENT_COUNT=$(count_files "$REPO_DIR/agents")
AGENT_CATS=$(count_dirs "$REPO_DIR/agents")
COMMAND_COUNT=$(count_files "$REPO_DIR/commands")
CATALOG_COUNT=$(find "$REPO_DIR/tools/catalog" -maxdepth 1 -name '*.md' ! -name 'README.md' 2>/dev/null | wc -l | tr -d ' ')
SKILLS_COUNT=$(count_dirs "$REPO_DIR/skills")

if prompt_yn "Install agents ($AGENT_COUNT files, $AGENT_CATS categories)?" "y"; then
  copy_tree "$REPO_DIR/agents" "$CLAUDE_DIR/agents" "agents"
fi

if prompt_yn "Install slash commands ($COMMAND_COUNT files)?" "y"; then
  copy_tree "$REPO_DIR/commands" "$CLAUDE_DIR/commands" "commands"
fi

if prompt_yn "Install catalog search commands (/catalog:*, $CATALOG_COUNT files)?" "y"; then
  copy_tree "$REPO_DIR/tools/catalog" "$CLAUDE_DIR/commands/catalog" "catalog commands"
fi

if prompt_yn "Install skills ($SKILLS_COUNT folders)?" "y"; then
  copy_tree "$REPO_DIR/skills" "$CLAUDE_DIR/skills" "skills"
fi

if prompt_yn "Install hooks?" "y"; then
  if [[ -f "$REPO_DIR/hooks/hooks.json" ]]; then
    if [[ "$DRY_RUN" == true ]]; then
      echo "[dry-run] would install hooks -> $CLAUDE_DIR/hooks/scripts/ and merge into $CLAUDE_DIR/settings.json"
    else
      mkdir -p "$CLAUDE_DIR/hooks/scripts"
      cp -r "$REPO_DIR/hooks/scripts/." "$CLAUDE_DIR/hooks/scripts/"

      # Claude Code doesn't read a standalone hooks.json for non-plugin
      # installs -- hooks must live under the "hooks" key in settings.json.
      # ${CLAUDE_PLUGIN_ROOT} (used in the source hooks.json) only resolves
      # inside an installed plugin, so substitute the real scripts path here.
      if [[ "$target_choice" == "2" ]]; then
        scripts_dir_value='${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts'
      else
        scripts_dir_value="$CLAUDE_DIR/hooks/scripts"
      fi
      python3 "$REPO_DIR/scripts/install_hooks.py" "$REPO_DIR/hooks/hooks.json" "$scripts_dir_value" "$CLAUDE_DIR/settings.json"
    fi
  fi
fi

if prompt_yn "Install rules?" "y"; then
  copy_tree "$REPO_DIR/rules" "$CLAUDE_DIR/rules" "rules"
fi

if prompt_yn "Install CLAUDE.md templates?" "y"; then
  copy_tree "$REPO_DIR/templates" "$CLAUDE_DIR/templates" "templates"
fi

if prompt_yn "Install context/mode files?" "n"; then
  copy_tree "$REPO_DIR/contexts" "$CLAUDE_DIR/contexts" "contexts"
fi

if prompt_yn "Copy MCP config reference (recommended.json)?" "n"; then
  if [[ "$DRY_RUN" == true ]]; then
    echo "[dry-run] would copy recommended.json -> $CLAUDE_DIR/mcp-configs/"
  else
    mkdir -p "$CLAUDE_DIR/mcp-configs"
    cp "$REPO_DIR/mcp-configs/recommended.json" "$CLAUDE_DIR/mcp-configs/recommended.json"
    echo "Copied recommended.json -> $CLAUDE_DIR/mcp-configs/"
    echo "Fill in credentials and merge the servers you need into your .mcp.json."
  fi
fi

echo ""
echo "========================================"
if [[ "$DRY_RUN" == true ]]; then
  echo "  Dry run complete. Nothing was copied."
else
  echo "  Done. Installed to: $CLAUDE_DIR"
fi
echo "========================================"
