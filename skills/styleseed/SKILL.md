---
name: styleseed
description: Design-judgment ruleset and component kit that make AI-generated UI look intentionally designed rather than templated
---

# StyleSeed — Design Judgment Engine

> Encodes design *judgment*, not just design *data* — a ruleset aimed at the gap between "output that compiles" and output that reads as deliberately designed.

This skill is a pointer, not a bundled copy: the ruleset, components, and
slash commands it describes live in the external `bitjaru/styleseed`
repository, not in this repo. Nothing under `skills/styleseed/` ships
those files directly — see Quick Start below for how to actually use it.

## What It Covers

- **Color discipline** — `#2A2A2A` as a softened near-black instead of pure `#000`, a 5-step gray scale, and a hard cap of one accent color per screen
- **Spatial rhythm** — deliberately uneven section heights and a 2:1 ratio between a stat's number and its unit label, so hierarchy reads at a glance
- **Information hierarchy** — clear card-vs-background separation and density that increases as the user drills in, rather than dumping everything at top level
- **Shadow & elevation** — capping shadow opacity around 4% (heavier shadows read as "generated," not designed) and substituting a hairline border for shadow in dark mode, where shadows barely register against a dark background
- **Component variance** — deliberately breaking repetition (never four visually identical KPI cards in a row; stagger content types) so the eye has landmarks instead of a uniform grid
- **Motion & feedback** — ~200ms for standard transitions, a spring curve for things entering the screen, ease-out for things leaving it

## Quick Start

This repo does not bundle StyleSeed's engine, components, or commands —
you need the external repo first:

```bash
# Clone it, then copy the engine into your own project
git clone https://github.com/bitjaru/styleseed
cp -r styleseed/engine/* your-project/

# Or just point Claude at the cloned checkout directly:
# "Refer to ./styleseed — read engine/CLAUDE.md and DESIGN-LANGUAGE.md"
```

## What's Included (in the external repo, not here)

- A set of brand-agnostic visual design rules
- A kit of React components (shadcn-style primitives, Tailwind CSS + Radix UI under the hood)
- A set of slash commands for applying the rules during a session (`/ss-page`, `/ss-review`, `/ss-audit`, `/ss-lint`, and others)
- Swappable brand "skins" modeled on Toss, Stripe, Linear, Vercel, Notion, Raycast, and Arc, for restyling the same components toward a different visual identity

Exact counts of rules/components/commands are intentionally omitted here
— they live in and change with the upstream repo; check it directly for
current numbers rather than trusting a snapshot in this file.

## Links

- **Repository:** https://github.com/bitjaru/styleseed
- **License:** MIT (per that repository)
