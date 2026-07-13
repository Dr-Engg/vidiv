---
name: list
description: "List all agents, commands, and skills bundled in this repo, optionally filtered by type or category. Use when the user wants a full inventory rather than a search."
---

# Catalog - List

## Input: $ARGUMENTS

Optional filter: a type (`agents`, `commands`, or `skills`) and/or a
category name (e.g. `03-infrastructure`, `git`).

## Instructions

1. Locate the catalog root(s) exactly as described in `search.md` step 1.
2. Walk the requested type(s) (or all three if no filter given), grouped by category folder.
3. Render one table per category:

```
### agents/03-infrastructure (17)

| Name | Description |
|------|--------------|
| kubernetes-specialist | Container orchestration master |
| terraform-engineer | Infrastructure as code specialist |
...
```

4. End with a total count per type and a grand total.
