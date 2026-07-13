---
name: git-advanced
description: Advanced git workflows including worktrees, bisect, interactive rebase, hooks, and recovery techniques
---

# Git Advanced

## Worktrees

```bash
# Create a worktree for a feature branch (avoids stashing)
git worktree add ../feature-auth feature/auth

# Create a worktree with a new branch
git worktree add ../hotfix-123 -b hotfix/123 origin/main

# List all worktrees
git worktree list

# Remove a worktree after merging
git worktree remove ../feature-auth
```

Each worktree is a separate working directory checked out from the same `.git` repository — object database and refs are shared, so there's no data duplication, but each worktree has its own `HEAD` and index. That's what lets you have two branches checked out at once without stashing: they're genuinely separate working trees, not two views of one.

## Bisect

```bash
# Start bisect, mark current as bad and a known-good commit
git bisect start
git bisect bad HEAD
git bisect good v1.5.0

# Git checks out a midpoint commit. Test it, then mark:
git bisect good   # if this commit works
git bisect bad    # if this commit is broken

# Automate with a test script
git bisect start HEAD v1.5.0
git bisect run npm test

# When done, reset
git bisect reset
```

`git bisect` is literally binary search over the commit range: given a known-good and known-bad commit with N commits between them, it checks out the midpoint, and your good/bad answer halves the remaining range — O(log₂ N) commits actually tested to find the exact commit that introduced a regression, versus O(N) if you checked every commit in sequence. For a range of 1,000 commits that's about 10 tests instead of 1,000, and it only works because bisection assumes a single monotonic transition from good to bad in the range — if the bug is flaky, or a later commit happens to mask an earlier regression, a bisect run can converge on the wrong commit. `git bisect run` automates the loop by using your test command's exit code as the good/bad signal, which is the fastest path whenever the regression has a reliable, scriptable reproduction.

## Interactive Rebase

```bash
# Rebase last 5 commits interactively
git rebase -i HEAD~5

# Common operations in the editor:
# pick   - keep commit as-is
# reword - change commit message
# edit   - stop to amend the commit
# squash - merge into previous commit, keep both messages
# fixup  - merge into previous commit, discard this message
# drop   - remove the commit entirely

# Rebase feature branch onto latest main
git fetch origin
git rebase origin/main

# Continue after resolving conflicts
git rebase --continue

# Abort if things go wrong
git rebase --abort
```

Rebase replays each commit's diff onto a new base one at a time — that's why conflicts can recur commit-by-commit and why `--continue` exists as a per-commit checkpoint rather than an all-or-nothing operation. `--abort` unwinds back to the pre-rebase state exactly because the original commits weren't touched yet; rebase builds new commits alongside the old ones and only moves the branch pointer at the very end.

## Git Hooks

```bash
#!/bin/sh
# .git/hooks/pre-commit

# Run linter on staged files only, excluding deletions
STAGED_FILES=$(git diff --cached --name-only --diff-filter=d | grep -E '\.(ts|tsx|js|jsx)$')
if [ -n "$STAGED_FILES" ]; then
  npx eslint $STAGED_FILES --fix
  git add $STAGED_FILES
fi
```

`--diff-filter=d` here is doing something specific: uppercase filter letters *select* that status, lowercase letters *exclude* it. `d` (lowercase) means "exclude deleted files" — so this lists every staged file except ones that were deleted, which matters because linting a path that no longer exists on disk would just fail. If you actually wanted only deleted files, you'd use uppercase `D` instead.

```bash
#!/bin/sh
# .git/hooks/commit-msg

# Enforce conventional commit format
COMMIT_MSG=$(cat "$1")
PATTERN="^(feat|fix|docs|style|refactor|test|chore)(\(.+\))?: .{1,72}$"

if ! echo "$COMMIT_MSG" | head -1 | grep -qE "$PATTERN"; then
  echo "Error: Commit message must follow Conventional Commits format"
  echo "Example: feat(auth): add OAuth2 login flow"
  exit 1
fi
```

Git passes the commit message as a file path in `$1` for this hook specifically — that's the contract for `commit-msg`, distinct from `pre-commit` (no arguments) and `pre-push` (remote name and URL as arguments, plus ref updates on stdin).

```bash
#!/bin/sh
# .git/hooks/pre-push

# Run tests before pushing
npm test
if [ $? -ne 0 ]; then
  echo "Tests failed. Push aborted."
  exit 1
fi
```

## Recovery Techniques

```bash
# Undo last commit but keep changes staged
git reset --soft HEAD~1

# Recover a deleted branch using reflog
git reflog
git checkout -b recovered-branch HEAD@{3}

# Recover a file from a specific commit
git checkout abc1234 -- path/to/file.ts

# Find lost commits (dangling after reset or rebase)
git fsck --lost-found
git show <dangling-commit-sha>

# Undo a rebase
git reflog
git reset --hard HEAD@{5}  # point before rebase started
```

The reflog is what makes most of this possible: it's a local, per-branch log of every position `HEAD` has pointed to, kept independently of the commit graph itself. A `reset --hard` or a rebase doesn't delete commits — it moves refs — so the old commits stay reachable via the reflog (and thus `git fsck`'s dangling-object search) until git's reflog expiry and garbage collection eventually prune them. Practically: the reflog and `fsck --lost-found` are each, in effect, a **Memento** for repository state — a snapshot of "where HEAD was" that lets you restore prior state without having to have predicted you'd need it.

## Useful Aliases

```bash
# ~/.gitconfig
[alias]
  lg = log --graph --oneline --decorate --all
  st = status -sb
  co = checkout
  unstage = reset HEAD --
  last = log -1 HEAD --stat
  branches = branch -a --sort=-committerdate
  stash-all = stash push --include-untracked
  conflicts = diff --name-only --diff-filter=U
```

`conflicts` reuses the same `--diff-filter` mechanism as the pre-commit hook above, this time with uppercase `U` to *select* unmerged (conflicted) paths specifically.

## Anti-Patterns

- Force-pushing to shared branches without `--force-with-lease`
- Rebasing commits that have already been pushed and shared
- Committing large binary files without Git LFS
- Using `git add .` without reviewing `git diff --staged`
- Not using `.gitignore` for build artifacts, dependencies, and secrets
- Keeping long-lived feature branches instead of merging frequently

## Checklist

- [ ] Worktrees used for parallel branch work instead of stashing
- [ ] `git bisect run` automates bug-finding with a test command whenever the regression is reliably scriptable
- [ ] Interactive rebase cleans up commits before merging to main
- [ ] Pre-commit hooks run linting on staged, non-deleted files
- [ ] Commit message format enforced via commit-msg hook
- [ ] `--force-with-lease` used instead of `--force` when force-pushing
- [ ] Reflog consulted before any destructive operation
- [ ] `.gitignore` covers build outputs, dependencies, and environment files
