---
name: manage-skills
description: Discover, list, create, edit, toggle, copy, move, and delete AI agent skills across 11 tools (Cursor, Claude, Agents, Windsurf, Copilot, Codex, Cline, Aider, Continue, Roo Code, Augment)
---

# Manage AI Agent Skills

Every major AI coding tool now reads some form of persistent, file-based instructions — but the directory layout, file naming, and scoping rules differ per tool, and several tools distinguish "always-on rules" from "on-demand skills" in ways that are easy to conflate. This skill is the map: where each tool looks, what format it expects, and how to perform the same operation (list, create, disable, copy, move) consistently across all of them.

## Supported Tools & Paths

### Directory-based, one-skill-per-subdirectory (SKILL.md format)

| Tool | Global Path | Project Path |
|------|------------|--------------|
| Agents (generic cross-tool convention) | `~/.agents/skills/<name>/SKILL.md` | `.agents/skills/<name>/SKILL.md` |
| Cursor (Skills — distinct from Cursor Rules, below) | `~/.cursor/skills/<name>/SKILL.md` | `.cursor/skills/<name>/SKILL.md` |
| Claude Code | `~/.claude/skills/<name>/SKILL.md` | `.claude/skills/<name>/SKILL.md` |

All three use the same format: a `SKILL.md` file per skill directory, YAML frontmatter (`name`, `description`) followed by markdown instructions, loaded on-demand when the description matches the task.

### Cursor Rules — a separate, always-on mechanism

Don't conflate this with Cursor Skills above. Cursor Rules are `.mdc` files in `.cursor/rules/` (project-scoped; no `SKILL.md` involved), and they behave differently: rules are always loaded as project context (coding conventions, stack choices), while skills activate on-demand by description match, the same as Claude Code skills. A request to "add a Cursor rule" and a request to "add a Cursor skill" land in different directories with different formats — confirm which one the user means before writing anything.

### Flat-file rule directories (one `.md`/`.txt` file per rule, no per-rule subdirectory)

These tools do **not** nest each rule in its own `<name>/` subdirectory — every rule is a single file directly inside the rules directory, and most concatenate all files in the directory into one instruction block:

| Tool | Project Path | Notes |
|------|--------------|-------|
| Cline | `.clinerules/<name>.md` | All `.md`/`.txt` files under `.clinerules/` are combined; files without frontmatter are always active, a `paths` frontmatter key scopes a rule to matching globs |
| Roo Code | `.roo/rules/<name>.md` (project), `~/.roo/rules/<name>.md` (global) | Files are read and appended alphabetically; global rules apply before project rules |
| Windsurf | `.windsurf/rules/<name>.md` | Each rule can set its own activation mode (always-on, glob-scoped, or model-decided) via frontmatter; there's a per-file and a total character budget, so don't treat this as unlimited storage |
| Continue | `.continue/rules/<name>.md` | Plain markdown, optional frontmatter |

If you're carrying over a habit from the SKILL.md tools above, the thing to unlearn is the per-skill subdirectory — creating `.clinerules/my-skill/my-skill.md` will not be read by Cline; it has to be `.clinerules/my-skill.md`.

### Single-file tools (one config file, no per-skill directory at all)

| Tool | Path | Notes |
|------|------|-------|
| Codex CLI | `AGENTS.md` at the project root (nested `AGENTS.md` files in subdirectories are also honored, scoped to that subtree) | Not under a `.codex/` directory — `AGENTS.md` is a cross-tool convention read directly from the repo root by Codex, and increasingly by other tools too |
| Copilot | `.github/copilot-instructions.md` (project) | This is repository-scoped, not a user-global file — Copilot's personal/user-level instructions are configured through editor settings, not a file under `~/.github/`; don't assume a global path exists for Copilot |
| Aider | `~/.aider.conf.yml` (global), `.aider.conf.yml` (project) | YAML config, not markdown instructions |
| Augment | `.augment-guidelines` (project root) | Dot-prefixed, no extension — plain markdown/text content. No documented global/user-level file; user-level guidance is set through the IDE extension's settings, not a home-directory file |

### Cursor plugins (read-only)

Plugin skills are cached at `~/.cursor/plugins/cache/<org>/<plugin>/<version>/skills/<name>/SKILL.md`. These are managed by Cursor's plugin system and should not be edited directly — changes will be overwritten on the next plugin sync.

## Skill File Format

For the SKILL.md tools (Agents, Cursor Skills, Claude Code):

```markdown
---
name: skill-name
description: Brief description of what this skill does
---

# Skill Name

Skill instructions go here. The AI agent reads this content
when the skill is activated.
```

For the flat-file rule tools (Cline, Roo Code, Windsurf, Continue), skills are plain `.md` files directly in the rules directory — frontmatter is optional and, where supported, used for activation scope (`paths:` globs on Cline, activation mode on Windsurf) rather than `name`/`description`.

## Operations

### List all skills

```bash
# SKILL.md tools
ls ~/.agents/skills/
ls ~/.cursor/skills/
ls ~/.claude/skills/

# Flat-file rule tools
ls .clinerules/
ls .roo/rules/ ~/.roo/rules/
ls .windsurf/rules/
ls .continue/rules/

# Count total skills across the SKILL.md tools
echo "Agents: $(ls ~/.agents/skills/ 2>/dev/null | wc -l | tr -d ' ')"
echo "Cursor: $(ls ~/.cursor/skills/ 2>/dev/null | wc -l | tr -d ' ')"
echo "Claude: $(ls ~/.claude/skills/ 2>/dev/null | wc -l | tr -d ' ')"

# Check single-file tools
test -f AGENTS.md && echo "Codex: exists" || echo "Codex: not found"
test -f .github/copilot-instructions.md && echo "Copilot: exists" || echo "Copilot: not found"
test -f ~/.aider.conf.yml && echo "Aider: exists" || echo "Aider: not found"
test -f .augment-guidelines && echo "Augment: exists" || echo "Augment: not found"
```

### Read a skill

```bash
cat ~/.cursor/skills/my-skill/SKILL.md
cat .clinerules/my-rule.md
```

### Create a new skill

```bash
# For Agents / Cursor Skills / Claude Code (SKILL.md format)
mkdir -p ~/.agents/skills/my-new-skill
cat > ~/.agents/skills/my-new-skill/SKILL.md << 'EOF'
---
name: my-new-skill
description: What this skill does
---

# My New Skill

Instructions for the agent go here.
EOF

# For Cline (flat file, no subdirectory)
mkdir -p .clinerules
cat > .clinerules/my-new-rule.md << 'EOF'
# My New Rule

Instructions go here.
EOF

# For Windsurf/Continue/Roo Code (flat file)
mkdir -p .windsurf/rules
cat > .windsurf/rules/my-new-rule.md << 'EOF'
# My New Rule

Instructions go here.
EOF

# For Codex (single project-root file)
cat > AGENTS.md << 'EOF'
Instructions for Codex go here.
EOF

# For Copilot (single file)
mkdir -p .github
cat > .github/copilot-instructions.md << 'EOF'
Instructions for Copilot go here.
EOF
```

### Enable / Disable a skill

Disabling renames the file to `.disabled` so the tool ignores it but the content is preserved:

```bash
# Disable
mv ~/.cursor/skills/my-skill/SKILL.md ~/.cursor/skills/my-skill/SKILL.md.disabled

# Enable
mv ~/.cursor/skills/my-skill/SKILL.md.disabled ~/.cursor/skills/my-skill/SKILL.md
```

For flat-file tools, the same rename works on the single rule file (e.g. `mv .clinerules/my-rule.md .clinerules/my-rule.md.disabled`).

### Copy a skill between tools

Copying across a SKILL.md tool boundary is a straight directory copy; copying into a flat-file tool means flattening the directory into a single file:

```bash
# Copy from Cursor Skills to Claude Code (same format, straight copy)
cp -r ~/.cursor/skills/my-skill ~/.claude/skills/my-skill

# Copy from a SKILL.md tool to a flat-file tool (adapt format — drop the
# per-skill subdirectory, frontmatter fields other than the body are lost)
mkdir -p .windsurf/rules
cp ~/.agents/skills/my-skill/SKILL.md .windsurf/rules/my-skill.md
```

### Move a skill

```bash
mv ~/.cursor/skills/my-skill ~/.agents/skills/my-skill
```

### Delete a skill

```bash
rm -rf ~/.cursor/skills/my-skill
rm .clinerules/my-rule.md
```

### Copy a skill from global to project scope

```bash
cp -r ~/.cursor/skills/my-skill .cursor/skills/my-skill
cp ~/.roo/rules/my-rule.md .roo/rules/my-rule.md
```

### Search across all skills

```bash
# Search by name
find ~/.agents/skills ~/.cursor/skills ~/.claude/skills -maxdepth 1 -type d 2>/dev/null | sort
find .clinerules .roo/rules .windsurf/rules .continue/rules -maxdepth 1 -type f 2>/dev/null | sort

# Search by content
grep -rl "search term" ~/.agents/skills/ ~/.cursor/skills/ ~/.claude/skills/ .clinerules/ 2>/dev/null
```

### Find disabled skills

```bash
find ~/.agents/skills ~/.cursor/skills ~/.claude/skills -name "*.disabled" 2>/dev/null
```

## Guidelines

- When the user asks to "manage skills", "list my skills", "create a skill", "copy a skill to X", or similar, use the paths and formats above.
- Always confirm before deleting skills.
- When copying between a SKILL.md tool and a flat-file rule tool, warn that frontmatter beyond the markdown body (and the per-skill directory structure) doesn't survive the conversion.
- Project-scoped skills override global skills of the same name.
- For single-file tools (Codex, Copilot, Aider, Augment), editing means replacing the entire file's content, and Codex/Copilot/Augment in particular have no reliable global/user-level path — treat them as project-scoped only.
- When creating skills, use kebab-case for directory or file names (e.g., `my-new-skill`).
