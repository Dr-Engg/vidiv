#!/usr/bin/env bash
# Power-loss safety net: snapshot the current working tree to a local
# autosave/wip branch after every file edit, without touching the active
# branch, HEAD, the working tree, or the real staging area. Silent no-op
# if there's nothing new to checkpoint.
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/../.." || exit 0

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0

BRANCH="autosave/wip"
IDX="$(mktemp -u)"
trap 'rm -f "$IDX"' EXIT

GIT_INDEX_FILE="$IDX" git add -A -- . >/dev/null 2>&1
TREE="$(GIT_INDEX_FILE="$IDX" git write-tree 2>/dev/null)" || exit 0

PARENT="$(git rev-parse --verify -q "refs/heads/$BRANCH" 2>/dev/null || git rev-parse --verify -q HEAD 2>/dev/null)"
[ -z "$PARENT" ] && exit 0

PARENT_TREE="$(git rev-parse -q "$PARENT^{tree}" 2>/dev/null)"
[ "$TREE" = "$PARENT_TREE" ] && exit 0

MSG="autosave: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
COMMIT="$(git commit-tree "$TREE" -p "$PARENT" -m "$MSG" 2>/dev/null)" || exit 0

git update-ref "refs/heads/$BRANCH" "$COMMIT" 2>/dev/null
exit 0
