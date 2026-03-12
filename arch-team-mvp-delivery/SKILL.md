---
name: arch-team-mvp-delivery
description: Stand up an architecture action team that converts scrutiny/risk findings into a concrete MVP approach and architecture documentation package with owners, milestones, and acceptance criteria.
---

# Architecture Team MVP Delivery

Create a reusable architecture team workflow that turns review outcomes into an implementation-ready MVP architecture package.

## Command

```bash
python3 .claude/skills/arch-team-mvp-delivery/scripts/build_mvp_architecture_package.py \
  --pack-dir stakeholder-pack \
  --review-dir stakeholder-pack/review \
  --out-dir stakeholder-pack/mvp
```

## Inputs

- `stakeholder-pack/design/*.md`
- `stakeholder-pack/review/loop-1.md`
- `stakeholder-pack/review/loop-2.md`
- `stakeholder-pack/review/loop-3.md`
- `stakeholder-pack/review/scrutiny-summary.md`
- `stakeholder-pack/review/review-panel.json`

## Outputs

- `stakeholder-pack/mvp/00-arch-team-charter.md`
- `stakeholder-pack/mvp/01-findings-action-log.md`
- `stakeholder-pack/mvp/02-mvp-proposed-approach.md`
- `stakeholder-pack/mvp/03-mvp-architecture.md`
- `stakeholder-pack/mvp/04-mvp-delivery-plan.md`
- `stakeholder-pack/mvp/05-mvp-decision-register.md`

## Execution Rules

- Preserve modular architecture boundaries from `design/03-architecture-spec.md`.
- Convert every critical/major finding into a tracked action with owner and due phase.
- If loops have no blocking findings, create proactive hardening actions from risk register and NFR/SLO gaps.
- Keep outputs stakeholder-ready for technical executives and architecture/developer leads.
