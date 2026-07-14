Sweep the codebase for general hygiene issues beyond dead code — leftover debug artifacts, stale comments, and unused dependencies. For unreachable code, unused imports/exports, and dead feature flags specifically, use `/refactoring:dead-code` instead — this command intentionally doesn't duplicate that scope.

## Steps

1. Find leftover debug statements:
   - `console.log`/`console.debug` (JS/TS), `print()`/`pdb.set_trace()` (Python), `fmt.Println` used for debugging (Go), `dbg!()` (Rust), `Console.WriteLine` used for debugging (C#).
   - Flag ones that look like debugging leftovers (not legitimate logging via a logger library) — a bare `console.log("here")` or `print(x)` with no surrounding context is the signature to look for.
2. Find stale TODO/FIXME/HACK comments:
   - Search for `TODO`, `FIXME`, `HACK`, `XXX` markers.
   - Cross-reference with git blame: a TODO untouched for 6+ months with no linked issue is a candidate to either action now or convert into a tracked issue.
   - Flag TODOs referencing something that's already been done (stale) vs. ones still accurate.
3. Find genuinely unused dependencies:
   - Compare `package.json`/`pyproject.toml`/`Cargo.toml`/`.csproj` dependencies against actual imports/usages in the codebase.
   - Check for packages only referenced in code that's already been removed.
   - Distinguish a truly unused dependency from one used only in config files, build scripts, or CI (which a naive import-grep would miss).
4. Find commented-out code blocks that have accumulated as clutter (not the "unreachable code after a return" case `/refactoring:dead-code` handles — this is old code someone commented out "just in case" and never removed):
   - Flag blocks with no explanatory comment for why they're kept commented.
5. Check for inconsistent formatting drift:
   - Run the project's own formatter (Prettier/Black/gofmt/rustfmt/`dotnet format`) in check mode and report any files it would reformat — this catches drift that happened outside normal formatter enforcement (a manual edit, a merge that bypassed a pre-commit hook).
6. Present findings grouped by category with confidence levels.
7. Apply removals only for high-confidence items; leave anything ambiguous for manual review.
8. Run tests after each removal batch to catch false positives.

## Format

```
Codebase Cleanup Report
========================

Debug statements left in: <N>
  - <file>:<line> - <statement>

Stale TODO/FIXME comments: <N>
  - <file>:<line> - "<comment>" (last touched: <date/commit>)

Unused dependencies: <N>
  - <package> (not imported anywhere; last used in <commit> if known)

Clutter (commented-out code, no reason given): <N>
  - <file>:<lines>

Formatting drift: <N> files would be reformatted

Safe to remove/fix: <N> items
Needs review: <N> items
```

## Rules

- Never remove code that might be used via dynamic imports, reflection, or string references.
- Preserve exports that are part of a public API or SDK — don't confuse this with dead-code removal; that's `/refactoring:dead-code`'s job.
- Skip test utilities, fixtures, and development-only code.
- Run the full test suite after removing each batch to catch false positives.
- Log removed code with clear commit messages for easy reversal.
- A TODO that's still accurate and actionable should become a tracked issue, not be silently deleted — deleting a valid TODO just loses the information.
