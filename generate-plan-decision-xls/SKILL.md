---
name: generate-plan-decision-xls
description: Reconcile PM-sourced Excel files against the Obsidian vault, surface conflicts for human review, write resolved state to vault, then generate updated Excel output to return to the PM. Trigger when user says "generate excel", "generate decision log", "generate plan", "reconcile", "regenerate files", "export to excel", or "generate from vault".
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
---

# PM Excel ↔ Vault Reconciliation + Generation

**Workflow:** PM sends Excel → diff vs vault → review report (no writes) → user resolves conflicts → write vault → generate output Excel → send back to PM.

**Conflicts block all writes and generation until resolved.**

---

## Inputs

Infer from context or ask:
- Source Decision Log Excel (from PM — in `~/Downloads/EH/latestsource/` or as specified)
- Source Project Plan Excel (from PM)
- Vault path (default: `~/code/Notes/CloudPlatformBuild/`)
- Output directory (default: `~/Downloads/EH/`)
- Date suffix (default: today `YYYY-MM-DD`)

---

## Phase 1 — Parse Both Sources

### Parse vault

```python
import re

VAULT = "/Users/jorucker/code/Notes/CloudPlatformBuild"

def parse_vault_decs(vault_path):
    text = open(f"{vault_path}/Decisions/Active Decisions.md").read()
    rows = {}
    seen = set()
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.strip('|').split('|')]
        if len(cols) < 6:
            continue
        m = re.match(r'DEC-(\d+)', cols[0].replace('⚠️', '').strip())
        if not m:
            continue
        dec_id = f"DEC-{int(m.group(1)):03d}"
        if dec_id in seen:
            continue
        seen.add(dec_id)
        rows[dec_id] = {
            'id': dec_id,
            'title':     cols[1].strip() if len(cols) > 1 else '',
            'status':    cols[2].strip().strip('`') if len(cols) > 2 else '',
            'category':  cols[3].strip() if len(cols) > 3 else '',
            'priority':  cols[4].strip() if len(cols) > 4 else '',
            'owner':     cols[5].strip() if len(cols) > 5 else '',
            'direction': cols[6].strip() if len(cols) > 6 else '',
        }
    return rows

def parse_vault_questions(vault_path):
    text = open(f"{vault_path}/Decisions/Open Questions.md").read()
    rows = {}
    seen = set()
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.strip('|').split('|')]
        m = re.match(r'Q-(\d+)', cols[0].strip()) if cols else None
        if not m:
            continue
        q_id = f"Q-{int(m.group(1)):03d}"
        if q_id in seen:
            continue
        seen.add(q_id)
        rows[q_id] = {
            'id': q_id,
            'question': cols[1].strip() if len(cols) > 1 else '',
            'blocking': cols[2].strip() if len(cols) > 2 else '',
            'owner':    cols[3].strip() if len(cols) > 3 else '',
            'source':   cols[4].strip() if len(cols) > 4 else '',
            'status':   cols[5].strip() if len(cols) > 5 else '',
        }
    return rows

vault_decs = parse_vault_decs(VAULT)
vault_questions = parse_vault_questions(VAULT)
print(f"Vault: {len(vault_decs)} DECs, {len(vault_questions)} open questions")
```

### Parse source Excel

```python
import openpyxl, warnings
warnings.filterwarnings("ignore")

# Column mapping: Excel col index (0-based) → vault field
# Adjust if Excel column order changes
DEC_COL_MAP = {
    0:  'id',         # DEC-NNN
    3:  'title',
    6:  'direction',
    8:  'category',   # Workstream
    11: 'status',
    12: 'priority',
    13: 'owner',
}

def parse_excel_decs(path):
    wb = openpyxl.load_workbook(path)
    ws = wb["RAID and Decision Log"]
    rows = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        v = str(row[0] or '').strip()
        if not re.match(r'DEC-\d+', v):
            continue
        dec_id = f"DEC-{int(re.search(r'DEC-(\d+)', v).group(1)):03d}"
        rows[dec_id] = {
            'id':        dec_id,
            'title':     str(row[3] or '').strip(),
            'direction': str(row[6] or '').strip(),
            'category':  str(row[8] or '').strip(),
            'status':    str(row[11] or '').strip(),
            'priority':  str(row[12] or '').strip(),
            'owner':     str(row[13] or '').strip(),
        }
    return rows

def parse_excel_questions(path):
    wb = openpyxl.load_workbook(path)
    if "Open Questions" not in wb.sheetnames:
        return {}
    ws = wb["Open Questions"]
    rows = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        v = str(row[0] or '').strip()
        m = re.match(r'Q-(\d+)', v)
        if not m:
            continue
        q_id = f"Q-{int(m.group(1)):03d}"
        rows[q_id] = {
            'id': q_id,
            'question': str(row[1] or '').strip(),
            'blocking': str(row[2] or '').strip(),
            'owner':    str(row[3] or '').strip(),
            'source':   str(row[4] or '').strip(),
            'status':   str(row[5] or '').strip(),
        }
    return rows

excel_decs = parse_excel_decs(SRC_DEC)
excel_questions = parse_excel_questions(SRC_DEC)
print(f"Excel: {len(excel_decs)} DECs, {len(excel_questions)} open questions")
```

---

## Phase 2 — Diff + Review Report (NO WRITES)

Compute and print the full conflict report. **Do not write anything until the user confirms.**

```python
from datetime import date

FIELDS = ['title', 'status', 'category', 'priority', 'owner', 'direction']

# Categorize every DEC
vault_only  = sorted(set(vault_decs) - set(excel_decs),  key=lambda x: int(x.split('-')[1]))
excel_only  = sorted(set(excel_decs) - set(vault_decs),  key=lambda x: int(x.split('-')[1]))
in_both     = sorted(set(vault_decs) & set(excel_decs),  key=lambda x: int(x.split('-')[1]))

conflicts = {}  # dec_id → {field: (vault_val, excel_val)}
for dec_id in in_both:
    v = vault_decs[dec_id]
    e = excel_decs[dec_id]
    field_diffs = {}
    for f in FIELDS:
        vv = (v.get(f) or '').strip()
        ev = (e.get(f) or '').strip()
        # Normalize status casing for comparison
        if vv.lower() != ev.lower() and not (vv == '' and ev == ''):
            field_diffs[f] = (vv, ev)
    if field_diffs:
        conflicts[dec_id] = field_diffs

# Open Questions diff
q_vault_only  = sorted(set(vault_questions) - set(excel_questions), key=lambda x: int(x.split('-')[1]))
q_excel_only  = sorted(set(excel_questions) - set(vault_questions), key=lambda x: int(x.split('-')[1]))
q_conflicts   = {}
for q_id in set(vault_questions) & set(excel_questions):
    v = vault_questions[q_id]
    e = excel_questions[q_id]
    diffs = {f: (v.get(f,''), e.get(f,'')) for f in ['question','blocking','owner','status']
             if (v.get(f,'') or '').strip().lower() != (e.get(f,'') or '').strip().lower()
             and not ((v.get(f,'') or '') == '' and (e.get(f,'') or '') == '')}
    if diffs:
        q_conflicts[q_id] = diffs

# Print report
print("=" * 70)
print(f"RECONCILIATION REPORT — {date.today().isoformat()}")
print("=" * 70)

print(f"\n── DECs: VAULT ONLY ({len(vault_only)}) — will be ADDED to Excel output")
for d in vault_only:
    print(f"   {d}: {vault_decs[d]['title'][:60]}")

print(f"\n── DECs: EXCEL ONLY ({len(excel_only)}) — will be ADDED to vault (requires resolution)")
for d in excel_only:
    print(f"   {d}: {excel_decs[d]['title'][:60]}")

print(f"\n── DECs: CONFLICTS ({len(conflicts)}) — BLOCKS generation until resolved")
for dec_id, diffs in conflicts.items():
    print(f"\n   {dec_id}: {vault_decs[dec_id]['title'][:55]}")
    for field, (vv, ev) in diffs.items():
        print(f"      {field}:")
        print(f"        VAULT: {vv[:70]}")
        print(f"        EXCEL: {ev[:70]}")

print(f"\n── Open Questions: VAULT ONLY ({len(q_vault_only)}) — added to output")
for q in q_vault_only:
    print(f"   {q}: {vault_questions[q]['question'][:60]}")

print(f"\n── Open Questions: EXCEL ONLY ({len(q_excel_only)}) — needs vault ingestion")
for q in q_excel_only:
    print(f"   {q}: {excel_questions[q]['question'][:60]}")

print(f"\n── Open Questions: CONFLICTS ({len(q_conflicts)})")
for q_id, diffs in q_conflicts.items():
    print(f"   {q_id}:")
    for field, (vv, ev) in diffs.items():
        print(f"      {field}: VAULT='{vv[:40]}' | EXCEL='{ev[:40]}'")

print("\n" + "=" * 70)
if conflicts or q_conflicts:
    print(f"STATUS: BLOCKED — {len(conflicts)} DEC conflict(s), {len(q_conflicts)} Q conflict(s)")
    print("Resolve each conflict above before proceeding.")
    print("For each: tell me which wins (vault / excel) or provide the correct value.")
else:
    print("STATUS: NO CONFLICTS — ready to proceed")
    print(f"  {len(excel_only)} Excel-only DECs will be added to vault")
    print(f"  {len(vault_only)} vault-only DECs will be added to Excel output")
print("=" * 70)
```

**Stop here. Present the report to the user. Do not proceed until:**
- All DEC conflicts resolved
- All Q conflicts resolved
- User confirms Excel-only DECs should be ingested to vault (or explicitly skipped)

---

## Phase 3 — Collect Resolutions

For each conflict, record the winning value. Format:

```python
# Populated interactively based on user input
resolutions = {
    # 'DEC-NNN': {'field': 'winning_value', ...},
    # 'Q-NNN':   {'field': 'winning_value', ...},
}

# For Excel-only DECs, ask: ingest to vault? True/False per DEC
excel_only_ingest = {
    # 'DEC-NNN': True,  # add to vault
    # 'DEC-NNN': False, # skip (carry forward in Excel only)
}
```

---

## Phase 4 — Write to Vault

Apply resolutions and new entries to `Active Decisions.md` and `Open Questions.md`.

```python
def update_vault_decisions(vault_path, vault_decs, resolved_decs, new_from_excel):
    """
    resolved_decs: dict of dec_id → merged field dict (post-resolution)
    new_from_excel: list of dec dicts to insert (Excel-only DECs approved for vault)
    """
    filepath = f"{vault_path}/Decisions/Active Decisions.md"
    text = open(filepath).read()
    lines = text.splitlines()
    new_lines = []
    for line in lines:
        if not line.startswith('|'):
            new_lines.append(line)
            continue
        cols = [c.strip() for c in line.strip('|').split('|')]
        m = re.match(r'DEC-(\d+)', cols[0].replace('⚠️', '').strip()) if cols else None
        if not m:
            new_lines.append(line)
            continue
        dec_id = f"DEC-{int(m.group(1)):03d}"
        if dec_id in resolved_decs:
            r = resolved_decs[dec_id]
            # Rebuild the row with resolved values, preserving column count
            while len(cols) < 7:
                cols.append('')
            cols[1] = r.get('title', cols[1])
            cols[2] = r.get('status', cols[2])
            cols[3] = r.get('category', cols[3])
            cols[4] = r.get('priority', cols[4])
            cols[5] = r.get('owner', cols[5])
            cols[6] = r.get('direction', cols[6])
            new_lines.append('| ' + ' | '.join(cols) + ' |')
        else:
            new_lines.append(line)

    # Append new DECs from Excel (find end of Decision Table)
    if new_from_excel:
        result_text = '\n'.join(new_lines)
        insert_rows = []
        for dec in sorted(new_from_excel, key=lambda d: int(d['id'].split('-')[1])):
            row = f"| {dec['id']} | {dec['title']} | {dec['status']} | {dec['category']} | {dec['priority']} | {dec['owner']} | {dec['direction']} |"
            insert_rows.append(row)
        # Insert before first blank line after last DEC row, or at end of table
        result_text += '\n' + '\n'.join(insert_rows)
        open(filepath, 'w').write(result_text)
    else:
        open(filepath, 'w').write('\n'.join(new_lines))

    print(f"Vault updated: {len(resolved_decs)} DECs resolved, {len(new_from_excel)} new DECs added")
```

---

## Phase 5 — Review (MANDATORY before generating output)

Run integrity checks against the output files before saving. **Failures block.**

```python
import warnings
warnings.filterwarnings("ignore")

issues = []
warnings_list = []

src_wb  = openpyxl.load_workbook(SRC_DEC)
out_wb  = openpyxl.load_workbook(OUT_DEC)
src_ws  = src_wb["RAID and Decision Log"]
out_ws  = out_wb["RAID and Decision Log"]

def read_dec_rows(ws):
    result = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        v = str(row[0] or '').strip()
        if re.match(r'DEC-\d+', v):
            result[v] = list(row)
    return result

src_decs_xl = read_dec_rows(src_ws)
out_decs_xl = read_dec_rows(out_ws)

# 1. No source DECs dropped
dropped = set(src_decs_xl) - set(out_decs_xl)
if dropped:
    issues.append(f"FAIL: Source DECs dropped: {sorted(dropped)}")
else:
    print(f"PASS: All {len(src_decs_xl)} source DECs present in output")

# 2. Source DEC data only changed where a resolution was applied
for dec_id in src_decs_xl:
    if dec_id in out_decs_xl:
        for i, (s, o) in enumerate(zip(src_decs_xl[dec_id], out_decs_xl[dec_id])):
            if str(s or '') != str(o or '') and dec_id not in resolutions:
                issues.append(f"FAIL: {dec_id} col{i+1} changed without resolution: '{s}' → '{o}'")

# 3. Open Questions not lost
src_oq = src_wb["Open Questions"] if "Open Questions" in src_wb.sheetnames else None
out_oq = out_wb["Open Questions"] if "Open Questions" in out_wb.sheetnames else None
src_q_ids = {str(r[0] or '').strip() for r in (src_oq.iter_rows(min_row=2, values_only=True) if src_oq else []) if re.match(r'Q-\d+', str(r[0] or ''))}
out_q_ids = {str(r[0] or '').strip() for r in (out_oq.iter_rows(min_row=2, values_only=True) if out_oq else []) if re.match(r'Q-\d+', str(r[0] or ''))}
lost_qs = src_q_ids - out_q_ids
if lost_qs:
    issues.append(f"FAIL: Open Questions lost: {sorted(lost_qs)}")
else:
    print(f"PASS: Open Questions — source {len(src_q_ids)}, output {len(out_q_ids)}")

# 4. Plan: all source tasks preserved
src_plan_wb = openpyxl.load_workbook(SRC_PLAN)
out_plan_wb = openpyxl.load_workbook(OUT_PLAN)
src_plan_ws = src_plan_wb["Next Gen Cloud"]
out_plan_ws = out_plan_wb["Next Gen Cloud"]

def read_task_map(ws):
    result = {}
    for r in range(1, ws.max_row + 1):
        v = str(ws.cell(r, 2).value or '').strip()
        if re.match(r'^\d+\.', v):
            result[v] = ws.cell(r, 4).value
    return result

src_tasks = read_task_map(src_plan_ws)
out_tasks = read_task_map(out_plan_ws)

dropped_tasks = set(src_tasks) - set(out_tasks)
if dropped_tasks:
    issues.append(f"FAIL: Plan tasks dropped: {sorted(dropped_tasks)[:10]}")
else:
    print(f"PASS: All {len(src_tasks)} source plan tasks preserved")

changed_tasks = [t for t in src_tasks if t in out_tasks and str(src_tasks[t] or '') != str(out_tasks[t] or '')]
if changed_tasks:
    issues.append(f"FAIL: Plan task descriptions changed (unexpected): {changed_tasks[:5]}")
else:
    print("PASS: No source plan task descriptions changed")

# 5. Pre-existing duplicate task IDs (warn, don't fail)
out_id_counts = {}
for r in range(1, out_plan_ws.max_row + 1):
    v = str(out_plan_ws.cell(r, 2).value or '').strip()
    if re.match(r'^\d+\.', v):
        out_id_counts[v] = out_id_counts.get(v, 0) + 1
src_id_counts = {}
for r in range(1, src_plan_ws.max_row + 1):
    v = str(src_plan_ws.cell(r, 2).value or '').strip()
    if re.match(r'^\d+\.', v):
        src_id_counts[v] = src_id_counts.get(v, 0) + 1
new_dupes = [k for k, c in out_id_counts.items() if c > 1 and src_id_counts.get(k, 0) <= 1]
pre_dupes = [k for k, c in out_id_counts.items() if c > 1 and src_id_counts.get(k, 0) > 1]
if new_dupes:
    issues.append(f"FAIL: New duplicate task IDs introduced: {new_dupes}")
if pre_dupes:
    warnings_list.append(f"WARN: Pre-existing duplicate task IDs (carried from source): {pre_dupes}")

# ── Verdict ──
print("\n" + "=" * 60)
for w in warnings_list:
    print(w)
if issues:
    print("\nREVIEW: BLOCKED")
    for issue in issues:
        print(f"  {issue}")
    raise SystemExit("Fix issues before distributing output.")
else:
    print("\nREVIEW: PASS — files safe to distribute")
    print(f"  {OUT_DEC}")
    print(f"  {OUT_PLAN}")
```

---

## Phase 6 — Generate Excel Output

Only runs after Phase 5 passes. Uses the now-resolved vault as source of truth.
Follows the same generation logic as before (insert new rows highlighted yellow, plan tasks for uncovered DECs).

See generation logic in `DEC_PLAN_COVERAGE` and known state below.

---

## Phase 7 — Log

```bash
./scripts/log.sh "Reconciled + generated Decision Log XLS (+N DECs resolved, +N new) and Project Plan XLS (+N tasks) — dated YYYY-MM-DD" --tag decision
```

---

## Known State — 2026-03-12

| File | DECs | Tasks |
|------|------|-------|
| Vault | 67 (DEC-001–072, missing 041–044) | — |
| latestsource Decision Log (base) | 51 (DEC-001–055) | — |
| latestsource Project Plan (base) | — | 477 numbered tasks; 1.1.2 ends at 1.1.2.69 row 83 |
| Output (2026-03-12) | 67 DECs | +28 tasks (1.1.2.70–1.1.2.97); 44 yellow rows |

**Pre-existing issues (in latestsource, not introduced by generation):**
- `1.1.2.54` appears twice: "ServiceNow API" (row 66) and "Close DEC-017" (row 68)
- `1.1.2.55` appears twice: "Network foundation…" (row 67) and "Close DEC-020" (row 69)

**Highlight map saved:** `/Users/jorucker/Downloads/EH/latestsource/plan_highlight_map.json` — 16 yellow (FFFFFF99) focus rows + structural theme fills

---

## DEC_PLAN_COVERAGE — 2026-03-11

```python
DEC_PLAN_COVERAGE = {
    # Foundational / directional — no delivery task
    "DEC-001": True, "DEC-002": True, "DEC-003": True, "DEC-004": True,
    "DEC-005": True, "DEC-006": True, "DEC-007": True, "DEC-008": True,
    "DEC-009": True, "DEC-010": True, "DEC-014": True, "DEC-016": True,
    "DEC-023": True,  # All Provisioning via Declarative Pipeline — no side doors (was DEC-072, renumbered 2026-03-11)
    "DEC-070": True,  # APM ID as Mandatory Pivot — governance principle
    # Covered by existing non-close plan tasks
    "DEC-011": "1.1.2.50", "DEC-012": "1.1.4.2", "DEC-013": "1.1.4.1",
    "DEC-015": "1.1.3.12", "DEC-018": True, "DEC-019": "1.1.2.7",
    "DEC-021": "1.1.2.8", "DEC-022": "1.1.4.10", "DEC-024": "1.1.2.52",
    # Close tasks in latestsource (pre-existing)
    "DEC-017": "1.1.2.54", "DEC-020": "1.1.2.55",
    "DEC-025": "1.1.2.56", "DEC-026": "1.1.2.57", "DEC-027": "1.1.2.58",
    "DEC-028": "1.1.2.59", "DEC-029": "1.1.2.60", "DEC-030": "1.1.2.61",
    "DEC-031": "1.1.2.62", "DEC-032": "1.1.2.63", "DEC-033": "1.1.2.64",
    "DEC-034": "1.1.2.65", "DEC-035": "1.1.2.66", "DEC-036": "1.1.2.67",
    "DEC-037": "1.1.2.68", "DEC-038": "1.1.2.69",
    # Close tasks added in 2026-03-12 output
    "DEC-039": "1.1.2.70", "DEC-040": "1.1.2.71",
    "DEC-045": "1.1.2.72", "DEC-046": "1.1.2.73", "DEC-047": "1.1.2.74",
    "DEC-048": "1.1.2.75", "DEC-049": "1.1.2.76", "DEC-050": "1.1.2.77",
    "DEC-051": "1.1.2.78", "DEC-052": "1.1.2.79", "DEC-053": "1.1.2.80",
    "DEC-054": "1.1.2.81", "DEC-055": "1.1.2.82",
    "DEC-056": "1.1.2.83", "DEC-057": "1.1.2.84", "DEC-058": "1.1.2.85",
    "DEC-059": "1.1.2.86", "DEC-060": "1.1.2.87", "DEC-061": "1.1.2.88",
    "DEC-062": "1.1.2.89", "DEC-063": "1.1.2.90", "DEC-064": "1.1.2.91",
    "DEC-065": "1.1.2.92", "DEC-066": "1.1.2.93", "DEC-067": "1.1.2.94",
    "DEC-068": "1.1.2.95", "DEC-069": "1.1.2.96", "DEC-071": "1.1.2.97",
    # DEC-072 renumbered to DEC-023 on 2026-03-11 — governance principle, no plan task
    # DEC-041–044 missing from vault — no plan tasks
}

```

---

## Updating This Skill

- After each run: update `DEC_PLAN_COVERAGE` and Known State table
- After resolving orphans: remove from the orphan list
- Note any new pre-existing issues found by the review step
