---
name: ingest-xls
description: "Ingest the Decision Log Excel and/or Project Plan Excel into the Obsidian vault. Diffs Excel state against vault (Active Decisions.md), reports new decisions and field conflicts, and optionally applies changes. Trigger when user says 'ingest', 'ingest xls', 'update from excel', 'sync decision log', 'load new decisions', or 'import xls'."
allowed-tools:
  - Bash
  - Read
---

# Ingest Excel → Vault

**Direction: Excel (external source) → Obsidian vault (source of truth).**
After applying, run `generate-plan-decision-xls` to regenerate the outbound Excel copies.

---

## Step 1 — Locate Files

Ask the user (or infer from context) for:
- Path to Decision Log Excel (required)
- Path to Project Plan Excel (optional)
- Whether to apply (`--apply`) or diff-only (default, safe)

Common locations:
```
~/Downloads/EH/AWS NextGen cloud - RAID and Decision Log JR*.xlsx
~/Downloads/EH/AWS NextGen Cloud Plan*.xlsx
```

---

## Step 2 — Diff-Only Run (always start here)

```bash
python -m pipeline decision ingest \
  --decision-log "<path-to-decision-log.xlsx>" \
  [--plan "<path-to-plan.xlsx>"]
```

This is **read-only**. It prints:
- `NEW (N)` — decisions in Excel not in vault (will be added on `--apply`)
- `CONFLICTS (N)` — decisions in both with changed fields (will be flagged ⚠️ on `--apply`)
- `UNCHANGED: N` — decisions that already match vault

Review the output with the user before proceeding.

---

## Step 3 — Apply to Vault (only after user confirms)

```bash
python -m pipeline decision ingest \
  --decision-log "<path-to-decision-log.xlsx>" \
  [--plan "<path-to-plan.xlsx>"] \
  --apply
```

What `--apply` does:
- Appends new DEC rows to the `## Decision Table` in `Active Decisions.md`
- Prefixes conflicting rows with `⚠️` for human review
- Updates the `_Last ingested:` header line
- Logs the action via `./scripts/log.sh --tag decision`

**Does NOT:**
- Overwrite existing vault decisions
- Modify the source Excel files
- Touch Open Questions.md (manual update if needed)

---

## Step 4 — Post-Apply Checklist

After applying:

1. **Review conflicts** in vault — open `Decisions/Active Decisions.md`, find rows with ⚠️, resolve field disagreements manually, remove ⚠️ prefix when done
2. **Update Open Questions** — if the Excel has new Q-NNN entries, sync `Decisions/Open Questions.md` manually (or use `generate-plan-decision-xls` to regenerate)
3. **Regenerate Excel output** — run `generate-plan-decision-xls` to produce a fresh dated Excel copy from the updated vault
4. **Log to td** — `td log "Ingested N new decisions from <filename>"`

---

## Full Command Reference

```bash
# Diff only (read-only, always safe):
python -m pipeline decision ingest -d ~/Downloads/EH/decision-log.xlsx

# With plan summary:
python -m pipeline decision ingest \
  -d ~/Downloads/EH/decision-log.xlsx \
  -p ~/Downloads/EH/plan.xlsx

# Apply:
python -m pipeline decision ingest \
  -d ~/Downloads/EH/decision-log.xlsx \
  --apply

# Include all RAID types (Risks, Issues, Actions — not just Decisions):
python -m pipeline decision ingest \
  -d ~/Downloads/EH/decision-log.xlsx \
  --all-types --apply

# Custom vault path:
python -m pipeline decision ingest \
  -d ~/Downloads/decision-log.xlsx \
  --vault ~/code/Notes/CloudPlatformBuild \
  --apply
```

---

## Conflict Resolution Guide

When `--apply` flags a row with ⚠️:

| Situation | Action |
|-----------|--------|
| Excel has newer status (proposed → accepted) | Update vault row, remove ⚠️ |
| Category mismatch (e.g., identity vs networking) | Pick correct category, update vault, remove ⚠️ |
| Excel has outdated data | Keep vault value, remove ⚠️ |
| Genuinely unclear | Add an Open Questions entry, leave ⚠️ until resolved |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Sheet 'RAID and Decision Log' not found` | Pass `--sheet "<exact-sheet-name>"` |
| No decisions parsed | Check that `Log Type` column contains "Decision"; use `--all-types` to bypass filter |
| `Active Decisions.md` not found | Confirm `--vault` path or check `$OBSIDIAN_VAULT` env var |
| New rows appear at wrong position | Table must have at least one existing `DEC-NNN` row; check file format |
