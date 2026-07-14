#!/usr/bin/env bash
# vidiv uninstaller (macOS/Linux) -- reverses what install.sh copied.
# Usage: ./uninstall.sh              interactive
#        ./uninstall.sh --dry-run    list what would happen, no removal, no prompts
#
# Only removes files that are byte-identical to this repo's copies, so
# anything you've locally modified is kept (and reported). settings.json
# is edited only to remove the hook entries the installer merged in --
# every other key is left untouched.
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
echo "  vidiv Uninstaller"
echo "========================================"
echo ""

if [[ "$DRY_RUN" == true ]]; then
  CLAUDE_DIR="$HOME/.claude"
  echo "[dry-run] target would default to: $CLAUDE_DIR"
else
  echo "1) Global  (~/.claude)"
  echo "2) Project (./.claude)"
  read -rp "Uninstall from [1/2]: " target_choice
  if [[ "$target_choice" == "2" ]]; then
    CLAUDE_DIR="$(pwd)/.claude"
  else
    CLAUDE_DIR="$HOME/.claude"
  fi
fi
echo "Target: $CLAUDE_DIR"
echo ""

remove_tree() {
  local src="$1" dest="$2" label="$3"
  if [[ ! -d "$src" || ! -d "$dest" ]]; then return; fi
  if [[ "$DRY_RUN" == true ]]; then
    echo "[dry-run] would remove $label from $dest (unmodified files only)"
    return
  fi
  local removed=0 kept=0 f rel target
  while IFS= read -r -d '' f; do
    rel="${f#"$src/"}"
    target="$dest/$rel"
    if [[ -f "$target" ]]; then
      if cmp -s "$f" "$target"; then
        rm "$target"
        removed=$((removed + 1))
      else
        kept=$((kept + 1))
      fi
    fi
  done < <(find "$src" -type f -print0)
  find "$dest" -depth -type d -empty -delete 2>/dev/null || true
  if [[ "$kept" -gt 0 ]]; then
    echo "Removed $label ($removed files; kept $kept locally-modified) from $dest"
  else
    echo "Removed $label ($removed files) from $dest"
  fi
}

if prompt_yn "Remove agents?" "y"; then
  remove_tree "$REPO_DIR/agents" "$CLAUDE_DIR/agents" "agents"
fi

if prompt_yn "Remove slash commands?" "y"; then
  remove_tree "$REPO_DIR/commands" "$CLAUDE_DIR/commands" "commands"
fi

if prompt_yn "Remove catalog search commands (/catalog:*)?" "y"; then
  remove_tree "$REPO_DIR/tools/catalog" "$CLAUDE_DIR/commands/catalog" "catalog commands"
  rmdir "$CLAUDE_DIR/commands" 2>/dev/null || true
fi

if prompt_yn "Remove skills?" "y"; then
  remove_tree "$REPO_DIR/skills" "$CLAUDE_DIR/skills" "skills"
fi

if prompt_yn "Remove hooks?" "y"; then
  if [[ "$DRY_RUN" == true ]]; then
    echo "[dry-run] would remove vidiv hook entries from $CLAUDE_DIR/settings.json and unmodified scripts from $CLAUDE_DIR/hooks/scripts/"
  else
    # Must match the value install.sh used, so the merged matcher-groups
    # can be reconstructed exactly for removal.
    if [[ "$target_choice" == "2" ]]; then
      scripts_dir_value='${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts'
    else
      scripts_dir_value="$CLAUDE_DIR/hooks/scripts"
    fi
    if [[ -f "$CLAUDE_DIR/settings.json" ]]; then
      python3 "$REPO_DIR/scripts/uninstall_hooks.py" "$REPO_DIR/hooks/hooks.json" "$scripts_dir_value" "$CLAUDE_DIR/settings.json"
    fi
    remove_tree "$REPO_DIR/hooks/scripts" "$CLAUDE_DIR/hooks/scripts" "hook scripts"
    rmdir "$CLAUDE_DIR/hooks" 2>/dev/null || true
  fi
fi

if prompt_yn "Remove rules?" "y"; then
  remove_tree "$REPO_DIR/rules" "$CLAUDE_DIR/rules" "rules"
fi

if prompt_yn "Remove CLAUDE.md templates?" "y"; then
  remove_tree "$REPO_DIR/templates" "$CLAUDE_DIR/templates" "templates"
fi

if prompt_yn "Remove context/mode files?" "y"; then
  remove_tree "$REPO_DIR/contexts" "$CLAUDE_DIR/contexts" "contexts"
fi

if prompt_yn "Remove MCP config reference (recommended.json)?" "y"; then
  mcp_target="$CLAUDE_DIR/mcp-configs/recommended.json"
  if [[ "$DRY_RUN" == true ]]; then
    echo "[dry-run] would remove $mcp_target (if unmodified)"
  elif [[ -f "$mcp_target" ]]; then
    if cmp -s "$REPO_DIR/mcp-configs/recommended.json" "$mcp_target"; then
      rm "$mcp_target"
      rmdir "$CLAUDE_DIR/mcp-configs" 2>/dev/null || true
      echo "Removed recommended.json from $CLAUDE_DIR/mcp-configs/"
    else
      echo "Kept $mcp_target (locally modified)"
    fi
  fi
fi

echo ""
echo "========================================"
if [[ "$DRY_RUN" == true ]]; then
  echo "  Dry run complete. Nothing was removed."
else
  echo "  Done. Uninstalled from: $CLAUDE_DIR"
  echo "  (Locally-modified files and your other"
  echo "   settings.json keys were left in place.)"
fi
echo "========================================"
