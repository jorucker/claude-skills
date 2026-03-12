---
name: decision-pipeline
description: Use when working with architectural decisions — ingesting a decision log, analyzing impact, reviewing and approving affected agents, or applying re-runs. Covers the full `python -m pipeline decision` workflow. Trigger when user says "decision pipeline", "ingest decisions", "apply decisions", or references the decision log CLI.
allowed-tools:
  - Bash
  - Read
  - Edit
---

# Decision Pipeline Workflow

The decision pipeline is a two-phase, human-in-the-loop process. Phase 1 analyzes impact and writes a change plan. Phase 2 applies approved agent re-runs.

## Prerequisites

- An existing pipeline output directory (e.g. `output/elevance-2026-03-02/`)
- A decision log file: either `.xlsx` (Excel) or `.md` (Markdown table)
- `openpyxl` installed: `pip3 install openpyxl`

---

## Phase 1 — Analyze

### From Excel (auto-detected, no LLM needed):
```bash
python -m pipeline decision analyze output/<run-dir> \
    --decisions "/path/to/decisions.xlsx"
```

### From Markdown:
```bash
python -m pipeline decision analyze output/<run-dir> \
    --decisions decisions.md
```

### Optional: Convert Excel to Markdown first (for inspection):
```bash
python -m pipeline decision convert "/path/to/decisions.xlsx" \
    --out decisions.md --direct
```

**Outputs written to `output/<run-dir>/`:**
- `decision_impact_report.md` — impact assessment table + scrutiny notes
- `decision_change_plan.md` — per-agent YAML blocks, all `approved: false`

---

## Phase 2 — Human Review (REQUIRED before apply)

1. Read `decision_impact_report.md` — review impact items and scrutiny notes
2. Read `decision_change_plan.md` — for each agent block, set `approved: true` for agents to re-run

```bash
# Review outputs
cat output/<run-dir>/decision_impact_report.md
cat output/<run-dir>/decision_change_plan.md
```

Edit the change plan: find each `approved: false` and set to `approved: true` for desired re-runs.

**To approve all agents at once (use with care):**
```bash
# Edit decision_change_plan.md — replace all approved: false with approved: true
```

---

## Phase 3 — Apply

```bash
python -m pipeline decision apply output/<run-dir>
```

**What happens:**
1. Reads `decision_change_plan.md` for `approved: true` entries
2. Loads `requirements_manifest.json` and augments with decision context
3. Re-runs each approved agent (writes updated `.md` to `output/<run-dir>/`)
4. Updates `.pipeline_output_state.json`
5. Auto-triggers HLD diagram re-run if any of these docs were regenerated:
   `reference_architecture`, `ou_structure`, `azure_mgmt_group`,
   `zero_trust_security`, `connectivity_architecture`,
   `automation_architecture`, `shared_enterprise_services`
6. Writes `decision_changelog.md`
7. Syncs outputs to Obsidian vault

---

## Post-Apply Steps

```bash
# Verify outputs
ls output/<run-dir>/  # check timestamps on regenerated docs
cat output/<run-dir>/decision_changelog.md

# Log to Obsidian
./scripts/log.sh "decision apply complete — <N> agents re-run" --tag decision
```

Update `Architecture/Design Change Log.md` in the Obsidian vault with a new entry.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Wrong sheet read from Excel | Use `--sheet "RAID and Decision Log"` flag |
| Decision type rows filtered out | Use `--all-types` to include RAID items |
| Agent fails with `AgentError` | Check API key; re-run with same plan (idempotent) |
| HLD diagrams not re-run | Verify at least one approved doc is in the trigger set |
| Obsidian sync skipped | Check `OBSIDIAN_VAULT` env var or vault path in `pipeline/obsidian.py` |
