---
name: slide-scrutiny-loops
description: Run a 3-loop executive + architecture scrutiny cycle over stakeholder slide content and produce a human-review-ready package. Use when asked to perform multiple scrutiny loops, harden slide narratives, and generate review findings before stakeholder readout.
---

# Slide Scrutiny Loops

Run exactly three scrutiny loops using the review panel and produce structured findings + final recommendations.

## Command

```bash
python3 .claude/skills/slide-scrutiny-loops/scripts/run_scrutiny_loops.py \
  --pack-dir stakeholder-pack \
  --review-dir stakeholder-pack/review \
  --loops 3
```

## Inputs

- `stakeholder-pack/executive-deck.md`
- `stakeholder-pack/architect-appendix.md`
- `stakeholder-pack/approval-brief.md`
- `stakeholder-pack/review/review-panel.json`

## Outputs

- `stakeholder-pack/review/loop-1.md`
- `stakeholder-pack/review/loop-2.md`
- `stakeholder-pack/review/loop-3.md`
- `stakeholder-pack/review/scrutiny-summary.md`
- `stakeholder-pack/review/human-review-package.md`

## Scrutiny Rules

- Run exactly 3 loops unless user explicitly changes loop count.
- Keep findings role-attributed (exec/architect/developer).
- Tighten acceptance on each loop:
  - Loop 1: coverage and missing content
  - Loop 2: coherence and contradiction checks
  - Loop 3: approval readiness and decision precision
