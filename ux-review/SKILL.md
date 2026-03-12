---
name: ux-review
description: UI/UX design review for metascroll. Reads project context and evaluates interface changes against product principles, user expectations, and quality standards. Use when reviewing new UI components, design changes, or interaction patterns.
---

# UX Review — metascroll

You are reviewing UI/UX for **metascroll** (https://metascroll.vercel.app), a mobile-first reading app surfacing curated stories from ancient sacred and philosophical texts.

## Product Context

Read these files to orient before reviewing:
- `SPEC.md` — locked decisions, data model, feature list, access tiers
- `src/app/globals.css` — design tokens, CSS utilities (.card-scroll, .reader-page, .tag-pill, etc.)
- `src/components/` — component patterns in use
- `docs/ux-workbench-research-brief.md` — UX criteria and weighted priorities
- `docs/ux-ia-model-evaluation.md` — IA and navigation decisions

## Design Principles (from research)

Ranked by weight:
1. **Cognitive load** (0.18) — never overload the reader; one thing at a time
2. **Evidence trust** (0.15) — AI content labeled; citations verified; nothing fabricated
3. **Navigational depth** (0.14) — reward curiosity; always a next step available
4. **Search as discovery** (0.13) — browsing > querying; surface what users don't know to search for
5. **Comparative reading** (0.12) — side-by-side traditions; parallel narratives; cross-refs
6. **Sensemaking support** (0.10) — help users build mental models across texts
7. **Connection visibility** (0.09) — show how stories relate; make the graph legible
8. **Orientation/wayfinding** (0.05) — always know where you are
9. **Research continuity** (0.04) — trail + checkpoints preserve investigation state

## Review Checklist

### Typography & Readability
- [ ] Body text uses `.prose-scroll` — serif, generous line-height, readable measure
- [ ] Kicker labels use `.reader-kicker` — uppercase, tracked, small
- [ ] Muted text uses `rgb(var(--muted-foreground))` — not raw gray values
- [ ] No wall of text without visual breathing room

### Interaction & Affordance
- [ ] Every interactive element has a visible hover/focus state
- [ ] Links that look like links behave like links (no dead labels)
- [ ] Non-interactive elements don't mimic interactive ones
- [ ] Empty states tell the user what to do, not what's missing ("Save a spot to come back to." not "No saved checkpoints yet.")

### Information Architecture
- [ ] Section labels are plain English, not system/developer jargon
- [ ] ("Keep exploring" not "Related nodes"; "Your trail" not "Path trail (session)")
- [ ] Hierarchy is clear: primary action > secondary > metadata
- [ ] Nothing shown that the user can't act on

### Mobile-first
- [ ] Tap targets ≥ 44px
- [ ] Content readable at 390px width without horizontal scroll
- [ ] Bottom nav (Feed / Search / Saved / Sign in) always accessible
- [ ] No hover-only interactions on touch surfaces

### AI & Trust
- [ ] AI-generated content labeled with model name or "AI summary"
- [ ] Source passages shown with verified badge
- [ ] Nothing presented as factual that wasn't verified at curation time

### Component Patterns
- [ ] Cards use `.card-scroll` — border, rounded-xl, padding
- [ ] Tags use `.tag-pill` — pill shape, muted bg
- [ ] Buttons use `.admin-btn-primary` or `.admin-btn-secondary` for admin, plain `reader-link` for inline
- [ ] No inline `style=` attributes except for computed values (e.g. positioning math)

## How to Run a Review

1. Read the component/page being reviewed
2. Take a screenshot with dev-browser at 390px (mobile) and 1440px (desktop)
3. Score against each checklist section (pass / warn / fail)
4. Flag anything that adds cognitive load without clear user benefit
5. Flag any label that uses developer/system terminology
6. Suggest the minimum change needed — don't redesign unless asked

## Common antipatterns to catch

- Labels like: "Investigation context", "Focus node", "Route:", "Evidence quick-view", "Pivots", "Route data"
- Static elements that look like they should be interactive (cards with counts but no link)
- Empty states that describe the absence ("No X yet") instead of the action ("Do Y")
- Sections visible to the user that only make sense to the developer building them
- Showing loading states that never resolve
- Desktop layouts that waste whitespace when a sidebar would serve the user
