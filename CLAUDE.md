# CLAUDE.md

Guidance for Claude Code when working inside this repo.

## What this repo is

A merged, deduplicated catalog of Claude Code agents/commands/skills/hooks
built from three upstream projects (see `NOTICE.md`). It's content to be
installed elsewhere, not an application — there's nothing to build or run
except the generator script and the installers.

## Source of truth / generated files

`README.md` and every `agents/<category>/README.md` contain sections
between `<!-- BEGIN:X -->` / `<!-- END:X -->` markers that are
**generated** by `scripts/generate_readme.py` from the actual agent/
command/skill files. Never hand-edit inside those markers — edit the
underlying `.md` files and rerun the script instead:

```bash
python scripts/generate_readme.py
```

Everything outside the markers (prose, "Quick Selection Guide", "Common
Combinations" sections in category READMEs) is hand-maintained narrative
and won't be touched by the script.

## Conventions

- Agent files: YAML frontmatter (`name`, `description`, `tools`, `model`)
  + persona body. See `CONTRIBUTING.md` for the exact shape.
- Command files: plain markdown, no frontmatter, first line is the
  one-line description used in generated tables.
- Skill files: `skills/<name>/SKILL.md` with `name`/`description`
  frontmatter.
- Kebab-case filenames throughout.

## When asked to add or change an agent/command/skill/hook

1. Follow `CONTRIBUTING.md` for the file's shape and location.
2. After the change, run `python scripts/generate_readme.py` and include
   the resulting README diffs in the same commit.
3. If the addition is adapted from another repo, add a line to
   `NOTICE.md`.

## Licensing constraint to respect

Do not pull content from `hesreallyhim/awesome-claude-code` (CC
BY-NC-ND — no derivatives) into this repo. Structural/procedural ideas
are fine to reimplement from scratch; verbatim or lightly-modified
content is not.
