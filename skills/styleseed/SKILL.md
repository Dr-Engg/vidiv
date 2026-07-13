---
name: styleseed
description: Design-judgment ruleset and component kit that make AI-generated UI look intentionally designed rather than templated
---

# StyleSeed — Design Judgment Engine

> Encodes design *judgment*, not just design *data* — a set of 69 visual rules aimed at the gap between "output that compiles" and output that reads as deliberately designed.

## What It Covers

- **Color discipline** — `#2A2A2A` as a softened near-black instead of pure `#000`, a 5-step gray scale, and a hard cap of one accent color per screen
- **Spatial rhythm** — deliberately uneven section heights and a 2:1 ratio between a stat's number and its unit label, so hierarchy reads at a glance
- **Information hierarchy** — clear card-vs-background separation and density that increases as the user drills in, rather than dumping everything at top level
- **Shadow & elevation** — capping shadow opacity around 4% (heavier shadows read as "generated," not designed) and substituting a hairline border for shadow in dark mode, where shadows barely register against a dark background
- **Component variance** — deliberately breaking repetition (never four visually identical KPI cards in a row; stagger content types) so the eye has landmarks instead of a uniform grid
- **Motion & feedback** — ~200ms for standard transitions, a spring curve for things entering the screen, ease-out for things leaving it

## Quick Start

```bash
# Copy the engine into your own project
cp -r styleseed/engine/* your-project/

# Or just point Claude at the source repo directly:
# "Refer to https://github.com/bitjaru/styleseed — read engine/CLAUDE.md and DESIGN-LANGUAGE.md"
```

## What's Included

- 69 brand-agnostic visual design rules
- 48 React components (shadcn-style primitives, Tailwind CSS v4 + Radix UI under the hood)
- 11 slash commands for applying the rules during a session (`/ss-page`, `/ss-review`, `/ss-audit`, `/ss-lint`, and others)
- Swappable brand "skins" modeled on Toss, Stripe, Linear, Vercel, Notion, Raycast, and Arc, for restyling the same components toward a different visual identity

## Links

- **Repository:** https://github.com/bitjaru/styleseed
- **Live demo:** https://styleseed-demo.vercel.app
- **License:** MIT
