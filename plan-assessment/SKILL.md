---
name: plan-assessment
description: >
  Council-based assessment of the project plan against its objectives.
  Seven domain-expert councils review the plan in parallel and identify:
  missing tasks, misaligned tasks, ordering issues, and parallelisation
  opportunities. A reconciliation pass resolves inter-council conflicts
  or surfaces them for human review. A facilitator synthesises findings
  into a ranked report. READ-ONLY — no plan changes made.
  Trigger when user says "assess the plan", "review the plan", "check
  the plan", "plan gaps", "missing tasks", "plan coverage", "what's
  missing from the plan", or "council review".
allowed-tools:
  - Bash
  - Read
  - Write
---

# Plan Assessment Skill

Council-based review of the project plan. Seven domain experts review
in parallel. Reconciliation agent resolves conflicts. Facilitator
synthesises into a ranked report. **Read-only — zero plan changes.**

---

## Step 1 — Locate Files

Ask the user (or infer from context) for:
- Path to the Project Plan Excel (default: `~/Downloads/EH/AWS NextGen Cloud Plan 022526.xlsx`)
- Obsidian vault path (default: `~/code/Notes/CloudPlatformBuild`)
- Output directory (default: `<vault>/Operations/`)
- Mode: full council (default) or decisions-only (`--decisions-only`)

```python
PLAN_EXCEL = "/path/to/AWS NextGen Cloud Plan 022526.xlsx"
VAULT      = "~/code/Notes/CloudPlatformBuild"
```

---

## Step 2 — Run the Assessment

### Full council (all 7 members):
```bash
python -m pipeline assess \
    "/path/to/AWS NextGen Cloud Plan 022526.xlsx" \
    --vault ~/code/Notes/CloudPlatformBuild
```

### Decisions-only (faster — decisions ↔ plan alignment only):
```bash
python -m pipeline assess \
    "/path/to/AWS NextGen Cloud Plan 022526.xlsx" \
    --vault ~/code/Notes/CloudPlatformBuild \
    --decisions-only
```

### With custom output directory:
```bash
python -m pipeline assess plan.xlsx --out ~/Downloads/assessment-2026-03-10/
```

---

## Step 3 — What Each Council Assesses

| # | Council | Domain |
|---|---------|--------|
| 1 | Identity & Security | Entra ID, PIM/JIT, RBAC, IGA, secrets, certificates |
| 2 | Network & Connectivity | Direct Connect, ExpressRoute, DNS, TGW, ANFW, IPv6, MCNP |
| 3 | Consumption & Orchestration | ServiceNow intake, Olympus vending, IaC, Day 2 ops, GitOps |
| 4 | Workload Runtime | K8s, containers, registry, build pipeline, pod network, policy |
| 5 | Governance & FinOps | Policy-as-code, tagging, SCPs, chargeback, audit, GCP |
| 6 | Programme Management | Scheduling, critical path, sequencing errors, parallelisation |
| 7 | Decisions | DEC-NNN ↔ plan task alignment; implementation without decision |

### Finding types per council:
- `missing_task` — work expected but absent
- `misaligned_task` — wrong phase, section, or owner
- `ordering_issue` — task appears before its prerequisite
- `parallel_track` — serial tasks with no data dependency (parallelisable)

---

## Step 4 — Reconciliation Pass

After all 7 councils complete, the reconciliation agent:
1. Detects conflicts (two councils give contradictory suggestions)
2. Resolves what it can (defers to the more authoritative domain)
3. Flags unresolvable conflicts for human review

Conflicts escalated to human review appear in:
- The console output: `⚠ N inter-council conflict(s) flagged for human review`
- The report: `## Conflicts for Human Review` section

---

## Step 5 — Output Files

Both written to `<vault>/Operations/` (or `--out` directory):

```
Plan Assessment 2026-03-10.md    ← full Obsidian report
plan_assessment_2026-03-10.json  ← JSON for programmatic use
```

### Report sections:
1. **Executive Summary** — 3–5 sentences, top risk, key action
2. **Top Findings** (ranked table) — top 10 by severity + impact
3. **Parallelisation Recommendations** — suggested revised sequencing for human review
4. **Conflicts for Human Review** — unresolved inter-council disagreements
5. **Council Findings by Domain** — full findings per council
6. **Suggested Task Additions** — all missing-task findings for plan update

---

## Step 6 — After the Assessment

The assessment is read-only. To act on findings:

### Add missing tasks to the plan:
Use the `/generate-plan-decision-xls` skill after updating the Obsidian
vault with the new tasks:
```bash
# First update vault/Operations/AWS NextGen Cloud Project Plan.md
# Then regenerate the Excel
# python -m pipeline generate-plan-xls  (generate-plan-decision-xls skill)
```

### Create td tasks for high-severity findings:
```bash
td add "Add IGA delivery tasks for DEC-002 (IDAM-001)" --priority high
```

### Log to Obsidian:
```bash
./scripts/log.sh "Plan assessment complete — N high findings, see Plan Assessment YYYY-MM-DD.md" --tag decision
```

---

## Known Defaults (as of 2026-03-10)

| Parameter | Default |
|-----------|---------|
| Plan Excel | `~/Downloads/EH/AWS NextGen Cloud Plan 022526.xlsx` |
| Vault | `~/code/Notes/CloudPlatformBuild` |
| Output | `<vault>/Operations/Plan Assessment YYYY-MM-DD.md` |
| Councils | All 7 (full run) |
| Model | `claude-opus-4-6` |
| Max tokens per council | 8,192 |
| Max tokens for facilitator | 16,000 |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Sheet 'Next Gen Cloud' not found` | Check Excel file — sheet name must match exactly |
| `openpyxl not installed` | `pip install openpyxl` |
| One council returns error report | Non-fatal — partial results still synthesised |
| Reconciliation fails | Non-fatal — findings passed through unreconciled |
| Vault context empty | Check `OBSIDIAN_VAULT` env var or `--vault` flag |
| Assessment takes >5 min | Normal — 7 parallel LLM calls + reconciliation + facilitation |
