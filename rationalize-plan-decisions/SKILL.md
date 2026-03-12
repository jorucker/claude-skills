---
name: rationalize-plan-decisions
description: "READ-ONLY drift analysis between the Obsidian vault (Active Decisions.md, Open Questions.md) and two Excel files (Decision Log, Project Plan). Reports conflicts and gaps — does NOT write to any Excel file. To generate updated Excel files, use the generate-plan-decision-xls skill instead. Trigger when user says 'rationalize', 'check for drift', 'compare vault to excel', 'find conflicts', or 'what's out of sync'."
allowed-tools:
  - Bash
  - Read
---

# Rationalize Plan ↔ Decision Log  *(Read-Only)*

**This skill is read-only — it reports drift and conflicts. It does NOT write to any Excel file.**
To generate updated Excel output files, use the `generate-plan-decision-xls` skill.

Cross-references vault state (Active Decisions.md, Open Questions.md) against both Excel files and reports:
- DECs in vault but missing from Excel
- DECs in Excel but missing from vault
- ID numbering conflicts / drift
- Plan tasks that reference decisions not in the log
- DECs with no corresponding delivery task in the plan

## What This Does

**Plan → Decision Log**: Finds `Decision - <topic>` tasks in the project plan that have no DEC-NNN entry in the log. Adds them as new DEC entries after the last existing DEC row.

**Decision Log → Plan**: Finds DEC entries (proposed or accepted/TBD) with no corresponding delivery task in the project plan. Adds them as new tasks inline within their section, immediately after the last existing task in that section.

All new rows are highlighted yellow for review before distributing.

---

## Step 1 — Locate Files

Ask the user (or infer from context) for:
- Path to RAID/Decision Log Excel (e.g. `~/Downloads/EH/AWS NextGen cloud - RAID and Decision Log JR - March5.xlsx`)
- Path to Project Plan Excel (e.g. `~/Downloads/EH/AWS NextGen Cloud Plan 022526.xlsx`)
- Output directory (default: same as input files, dated suffix `YYYY-MM-DD`)

```python
SRC_DEC  = "/path/to/decision-log.xlsx"
SRC_PLAN = "/path/to/project-plan.xlsx"
OUT_DEC  = "/path/to/decision-log-YYYY-MM-DD.xlsx"
OUT_PLAN = "/path/to/project-plan-YYYY-MM-DD.xlsx"
```

---

## Step 2 — Read Both Files

### Decision Log Schema (sheet: "RAID and Decision Log")
Headers at row 1. Key columns (1-indexed):
| Col | Field |
|-----|-------|
| 1 | Log Item ID (e.g. `DEC-041`) |
| 2 | Log Type (`Decision`) |
| 3 | RAID Type / Title |
| 4 | Description / Context |
| 5 | Options |
| 6 | Decision |
| 7 | Rationale |
| 8 | Workstream |
| 9 | Date Raised |
| 10 | Date Decided |
| 11 | Status |
| 12 | Priority |
| 13 | Owner |
| 14 | Approver |
| 15 | Impact |
| 16 | Target/Due Date |
| 17 | Response / Notes |
| 18 | Related IDs |
| 19 | Links / Artifacts |
| 20 | Latest Update |

Read all rows. Track: existing DEC IDs (set), row number of last DEC entry, next available DEC number.

```python
import openpyxl

wb = openpyxl.load_workbook(SRC_DEC, data_only=True)
ws = wb["RAID and Decision Log"]

existing_decs = {}   # dec_id -> row_number
for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
    if row[0] and str(row[0]).startswith("DEC-"):
        existing_decs[str(row[0]).strip()] = row_num

last_dec_row = max(existing_decs.values()) if existing_decs else 1
last_dec_num = max(int(k.split("-")[1]) for k in existing_decs if k.split("-")[1].isdigit())
next_dec_num = last_dec_num + 1
```

### Project Plan Schema (sheet: "Next Gen Cloud")
Headers at row 4. Data starts at row 5. Columns 19+ are Gantt chart — ignore for logic, preserve on write.
| Col | Field |
|-----|-------|
| 2 | Task ID (hierarchical, e.g. `1.1.2.4`) |
| 3 | Program Increment / Phase |
| 4 | Work Packages (description) |
| 6 | Stream Owner |
| 7 | Team (Dependency) |
| 9 | Business Days |
| 10 | Start Date |
| 11 | End Date |
| 12 | Dependency #1 |
| 13 | Dependency #2 |
| 17 | Percent Complete |
| 18 | Status |

```python
wb2 = openpyxl.load_workbook(SRC_PLAN, data_only=True)
ws2 = wb2["Next Gen Cloud"]

plan_tasks = {}   # task_id -> row_number
plan_decision_tasks = []   # tasks explicitly labelled "Decision - <topic>"

for row_num, row in enumerate(ws2.iter_rows(min_row=5, max_row=450, values_only=True), start=5):
    tid = str(row[1] or "").strip()
    desc = str(row[3] or "").strip()
    if tid:
        plan_tasks[tid] = row_num
        # Only match tasks whose description STARTS with "Decision -" (the plan's convention
        # for explicit decision tasks). Avoids false positives like milestone text that merely
        # contains the word "decision" somewhere in the body.
        if desc.lower().startswith("decision -") and "." in tid and tid.count(".") >= 2:
            plan_decision_tasks.append({"id": tid, "row": row_num, "desc": desc, "owner": row[5], "status": row[17]})
```

---

## Step 3 — Cross-Reference

### A. Plan Decision Tasks → New DECs

For each plan decision task, check if a DEC already covers it. Use this mapping as a starting reference (expand as needed):

```python
DEC_COVERS_PLAN_TASK = {
    "DEC-012": ["1.1.4.2"],   # K8s tech stack
    "DEC-013": ["1.1.4.1"],   # K8s tenancy/NaaS
    "DEC-015": ["1.1.3.12"],  # Workload placement
    "DEC-019": ["1.1.2.7"],   # AI service
    "DEC-021": ["1.1.2.8"],   # AI Observability
    "DEC-025": ["1.1.2.39","1.1.2.40","1.1.2.41","1.1.2.42","1.1.2.43"],
    "DEC-041": ["1.1.2.6"],   # SCM & DevOps Tool
    "DEC-042": ["1.1.2.9"],   # Automation Platform
    "DEC-043": ["1.1.4.5"],   # Container Registry
    "DEC-044": ["1.1.4.1"],   # K8s tenancy model
}
covered_plan_ids = {pid for ids in DEC_COVERS_PLAN_TASK.values() for pid in ids}

new_decs_needed = [t for t in plan_decision_tasks if t["id"] not in covered_plan_ids]
# Also exclude milestones (M prefix) and workflow tasks (no meaningful DEC mapping)
new_decs_needed = [t for t in new_decs_needed
                   if not str(t["id"]).startswith("M")
                   and "workflow" not in str(t.get("desc","")).lower()
                   and "operationalized" not in str(t.get("desc","")).lower()]
```

For each item in `new_decs_needed`, create a DEC entry with the next available DEC number.

### B. DECs → Missing Plan Delivery Tasks

Maintain a coverage map. DECs with `False` need a new delivery task. Use judgment to classify:
- `True` = directional decision, no delivery task needed (e.g. rejected options like DEC-009 ESG)
- `"1.1.x.y"` = covered by existing plan task
- `False` = needs a new delivery task

```python
DEC_PLAN_COVERAGE = {
    "DEC-011": False,  # Org structure ratification
    "DEC-017": False,  # VM lifecycle policy
    "DEC-022": False,  # Pod network final decision
    "DEC-023": False,  # IPv6 exception process
    "DEC-024": False,  # Observability platform close
    "DEC-028": False,  # GitOps tool selection
    "DEC-030": False,  # Policy enforcement engine
    "DEC-034": False,  # Container build service
    # ... add new DECs as they are created
}
missing_from_plan = [dec for dec, cov in DEC_PLAN_COVERAGE.items() if cov is False]
```

---

## Step 4 — Find Inline Insertion Points

### Decision Log
Insert new DECs immediately after the row of the last existing DEC (not after blank rows).

```python
insert_after_dec_row = last_dec_row  # e.g. row 44 for DEC-040
```

### Project Plan
For each new task, find the last row of its parent section by prefix matching on task ID:

```python
def find_section_last_row(ws, prefix):
    """Find the last row whose task ID starts with prefix."""
    last_row = None
    for row_num, row in enumerate(ws.iter_rows(min_row=5, max_row=450, values_only=True), start=5):
        tid = str(row[1] or "").strip()
        if tid.startswith(prefix) and tid != prefix.rstrip("."):
            last_row = row_num
    return last_row

# Example: new task 1.1.2.50 → section prefix "1.1.2."
# Example: new task 1.1.4.10 → section prefix "1.1.4."
```

**CRITICAL:** Process insertions in **reverse row order** (highest row first) so that earlier row numbers remain valid as rows shift.

```python
insertions = sorted(insertions, key=lambda x: x["anchor_row"], reverse=True)
```

---

## Step 5 — Write Updated Files

```python
import shutil
from openpyxl.styles import PatternFill, Font

yellow = PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid")
bold   = Font(bold=True)

# --- Decision Log ---
shutil.copy(SRC_DEC, OUT_DEC)
dec_wb = openpyxl.load_workbook(OUT_DEC)
dec_ws = dec_wb["RAID and Decision Log"]

dec_ws.insert_rows(insert_after_dec_row + 1, amount=len(new_dec_entries))
for i, entry in enumerate(new_dec_entries):
    wr = insert_after_dec_row + 1 + i
    for col, val in enumerate(entry, start=1):
        cell = dec_ws.cell(row=wr, column=col, value=val)
        cell.fill = yellow
        if col == 1:
            cell.font = bold
dec_wb.save(OUT_DEC)

# --- Project Plan ---
shutil.copy(SRC_PLAN, OUT_PLAN)
plan_wb = openpyxl.load_workbook(OUT_PLAN)
plan_ws = plan_wb["Next Gen Cloud"]

# Group by anchor_row, process reverse order
from collections import defaultdict
by_anchor = defaultdict(list)
for item in new_plan_tasks:
    by_anchor[item["anchor_row"]].append(item)

for anchor in sorted(by_anchor.keys(), reverse=True):
    tasks = by_anchor[anchor]
    plan_ws.insert_rows(anchor + 1, amount=len(tasks))
    for i, task in enumerate(tasks):
        wr = anchor + 1 + i
        data = {2: task["id"], 3: task.get("pi",""), 4: task["desc"],
                6: task.get("owner",""), 7: task.get("team",""),
                9: task.get("days",""), 10: task.get("start",""),
                11: task.get("end",""), 12: task.get("dep1",""),
                17: 0, 18: task.get("status","Not Started")}
        for col, val in data.items():
            cell = plan_ws.cell(row=wr, column=col, value=val)
            cell.fill = yellow
            if col == 2:
                cell.font = bold
plan_wb.save(OUT_PLAN)
```

---

## Step 6 — Verify and Report

After saving, reload both files and verify:
1. New DEC rows appear in sequence after the last existing DEC
2. New plan tasks appear within their sections (not at the bottom)
3. No existing rows were overwritten

Print a summary:
```
Decision Log:  +N new DECs (DEC-NNN to DEC-MMM) added after row R
Project Plan:  +N new tasks added inline in sections X, Y, Z
Output files:
  <OUT_DEC>
  <OUT_PLAN>
```

---

## Step 7 — Update Obsidian and td

```bash
./scripts/log.sh "Plan ↔ Decision log rationalized — +N DECs, +N plan tasks" --tag decision
```

Update `Operations/AWS NextGen Cloud Project Plan.md` in Obsidian to reflect new task IDs and DEC numbers.

---

## Known Mappings (Current State as of 2026-03-09)

### DECs → Plan Tasks (covered)
| DEC | Plan Task(s) |
|-----|-------------|
| DEC-001..010 | Directional/foundational — no delivery task needed |
| DEC-012 | 1.1.4.2 (tech stack) |
| DEC-013 | 1.1.4.1 (K8s tenancy) |
| DEC-015 | 1.1.3.12 (workload placement) |
| DEC-019 | 1.1.2.7 (AI service) |
| DEC-021 | 1.1.2.8 (AI observability) |
| DEC-025 | 1.1.2.39–43 (MCNP/SN) |
| DEC-041 | 1.1.2.6 (SCM tool) |
| DEC-042 | 1.1.2.9 (automation platform) |
| DEC-043 | 1.1.4.5 (container registry) |
| DEC-044 | 1.1.4.1 (K8s tenancy model) |

### DECs → Plan Tasks (added 2026-03-09, highlighted yellow)
| DEC | New Plan Task |
|-----|--------------|
| DEC-011 | 1.1.2.50 |
| DEC-023 | 1.1.2.51 |
| DEC-024 | 1.1.2.52 |
| DEC-028 | 1.1.2.53 |
| DEC-017 | 1.1.2.54 |
| DEC-022 | 1.1.4.10 |
| DEC-030 | 1.1.4.11 |
| DEC-034 | 1.1.4.12 |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `DrawingML support is incomplete` warning | Safe to ignore — Gantt chart shapes are not preserved but data is intact |
| New rows appear at wrong position | Check `find_section_last_row()` — prefix must end with `.` to avoid matching parent sections |
| `insert_rows` corrupts Gantt formulas | Expected — Gantt columns (19+) use relative date formulas; new rows will have empty Gantt cells |
| Task IDs out of numeric order | New IDs skip numbers (e.g. 1.1.2.50 after 1.1.2.48) — this is intentional to avoid renumbering existing tasks |
| DEC-NNN collision | Always read `next_dec_num` dynamically from the file, never hardcode |
