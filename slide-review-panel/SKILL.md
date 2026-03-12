---
name: slide-review-panel
description: Build and verify an executive + architecture slide review panel for Goose workflows. Use when asked to check if a review team is available to call, create role-based reviewers, or establish review ownership before scrutiny loops.
---

# Slide Review Panel

Create a reusable, role-based review panel definition that Goose can invoke before content scrutiny.

## Command

```bash
python3 .claude/skills/slide-review-panel/scripts/check_review_panel.py \
  --pack-dir stakeholder-pack \
  --out-dir stakeholder-pack/review
```

## Inputs

- `stakeholder-pack/executive-deck.md`
- `stakeholder-pack/architect-appendix.md`
- `stakeholder-pack/approval-brief.md`

## Outputs

- `stakeholder-pack/review/review-panel.json`
- `stakeholder-pack/review/review-panel-status.md`

## Execution Rules

- Treat panel as available only if all required inputs exist.
- Keep panel modular and role-based (no tool lock-in).
- Fail fast with clear blockers when required files are missing.
