---
name: fetch
description: "Print the full definition of a specific agent, command, or skill from this repo by name. Use when the user knows the name and wants its full content, e.g. before installing or invoking it."
---

# Catalog - Fetch

## Input: $ARGUMENTS (the name of an agent, command, or skill)

## Instructions

1. Locate the catalog root(s) exactly as described in `search.md` step 1.
2. Find the file whose name matches `$ARGUMENTS` (agent: `<name>.md`,
   command: `<name>.md`, skill: `<name>/SKILL.md`). If more than one type
   matches the same name, show all matches with their type and category so
   the user can disambiguate.
3. Print the file's full content verbatim, prefixed with its path relative
   to the catalog root.
4. If nothing matches, suggest running `/catalog:search <name>` instead.
