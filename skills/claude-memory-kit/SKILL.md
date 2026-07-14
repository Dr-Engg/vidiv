---
name: claude-memory-kit
description: Persistent memory system for Claude Code using a two-layer architecture (hot cache + durable knowledge store), safety hooks against context loss, and an end-of-day synthesis workflow.
---

# Claude Memory Kit

Claude Code starts every session with no memory of the last one. This skill is a pattern for giving it durable memory across sessions and projects using only files already in the repo — no external service, database, or API.

## Two-layer architecture

The core design decision is splitting memory into two layers with different tradeoffs, rather than one undifferentiated memory file:

| Layer | What it is | Cost to read | Capacity |
|---|---|---|---|
| **Hot cache** (`MEMORY.md`) | A short, always-loaded file — current priorities, active decisions, in-flight work | Free — it's loaded into context automatically at session start, no retrieval step | Small by construction: it competes with everything else for context-window budget, so it has to stay terse |
| **Durable store** (a knowledge wiki: topic files linked with `[[wikilinks]]`) | The long tail — decisions made months ago, architecture rationale, resolved issues, per-project conventions | Not free — Claude has to decide to look something up (grep, read a linked file) before it's in context | Effectively unbounded; scales with disk, not with the context window |

This is the same tradeoff as an in-process cache versus a database: the hot cache is fast because it's small and always present, and it's small *because* it's always present — anything you put there is a permanent tax on every session's context budget. The durable store carries no per-session cost until something in it is actually needed, at the price of a retrieval step (and the risk that Claude never thinks to look). The design rule that falls out of this: only put in `MEMORY.md` what you'd want restated at the start of literally every session; everything else belongs in the wiki, one hop away via a link or a search.

Multi-project setups get one hot cache and one wiki root per project, so unrelated projects don't pollute each other's always-loaded context.

## Safety hooks

Two places context gets silently lost if nothing guards them: **compaction** (the context window fills up and older turns get summarized away) and **long sessions that end without a save step** (the process exits, the day's decisions were never written down). The mitigation in both cases is the same — trigger a write to the durable store *before* the loss happens, not after: a hook that fires as the context approaches its compaction threshold, and a habit (or an end-of-session hook) that writes a synthesis before the session closes. Treat "did today's decisions get written to the wiki" as the thing you're actually protecting, not the raw transcript — the transcript is disposable once its conclusions are captured.

## End-of-day synthesis (workflow, not a bundled command)

This skill doesn't ship a `/close-day` slash command — a SKILL.md provides guidance the model follows once loaded, not an installable command (see `commands/` in this repo for actual slash commands; `commands/documentation/memory-bank.md` is a close relative worth pairing with this skill if you want a literal `/memory-bank`-style command). What it does provide is the pattern to ask for directly: prompt Claude with something like *"Do an end-of-day synthesis: scan what changed this session, pull out decisions and open threads, and write them into the hot cache and wiki in one pass."* Structurally this is a **Memento** — it's a snapshot of "where things stand" taken by something that's about to lose its own state (the session ending), handed to an external store so a *different* session later can restore from it without having lived through the original conversation.

## Project tour (workflow, not a bundled command)

Likewise, there's no separate `/tour` command — ask directly: *"Give me a tour of this project's memory: what's in `MEMORY.md`, what the wiki covers, and where the gaps are."* Useful the first time a new session (or a new person) needs to get oriented against an existing memory store rather than reading every file cold.

## Setting it up in a project

1. Create `MEMORY.md` at the project root with a short "current state" section — active priorities, anything mid-flight, links into the wiki for detail.
2. Create a `knowledge/` (or similarly named) directory for the wiki: one file per topic, cross-linked with `[[wikilinks]]` rather than duplicated across files.
3. Point CLAUDE.md (or the equivalent project instructions file) at `MEMORY.md` so it loads automatically, and note the wiki's location so Claude knows where to look for anything not in the hot cache.
4. Wire a compaction-adjacent hook (or a habit) that writes a short synthesis to the wiki before long sessions end — or, if you want this as an actual literal slash command rather than a prompted workflow, add one under `commands/` (e.g. `commands/workflow/close-day.md`) following this skill's pattern.

Adapted from the Karpathy/Cole Medin knowledge-base pattern, simplified for daily CLI use rather than a standing knowledge-management product.
