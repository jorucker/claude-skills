---
name: tyson-sprint-plan
description: Generate a Sprint Plan slide as a .pptx file in the Tyson MSR deck style (Open Sans fonts, #7F091C dark red headers, story-grouped table with merged cells). Use when asked to "generate sprint plan", "build sprint slide", "create sprint pptx", or "visualize sprint plan".
---

# Tyson Sprint Plan Slide Generator

Generates a single-slide `.pptx` Sprint Plan in the Tyson Monthly Status Report visual style.
Stories are grouped with merged cells; row height auto-fits to the slide.

## Command

```bash
cd /Users/jorucker/code/tysontransformation

python3 scripts/gen_sprint_plan_pptx.py \
  --data data/sprint8_plan.json \
  --source "/Users/jorucker/Downloads/tysonsource/2026-3-11 Monthly Status Reporting.pptx" \
  --out output/sprint8_plan.pptx

open output/sprint8_plan.pptx
```

## Arguments

| Argument | Required | Description |
|---|---|---|
| `--data` | Yes | JSON file with sprint title and stories (see schema below) |
| `--out` | Yes | Output `.pptx` file path |
| `--source` | No | Source MSR `.pptx` to copy Deloitte logo from |

## Data Schema (`data/sprint8_plan.json`)

```json
{
  "title": "Proposed Sprint 8 (April - June)",
  "stories": [
    {
      "story": "Story Name",
      "tasks": [
        { "task": "Task description", "owner": "Owner Name" }
      ]
    }
  ]
}
```

- `title` — slide title (large, top-left)
- `stories` — list of story groups; each story's tasks become merged table rows
- Add/remove stories and tasks freely — row height auto-scales to fit

## Style Reference

All formatting derived from the Tyson Monthly Status Report deck:

| Element | Value |
|---|---|
| Slide size | 13.333" × 7.500" |
| Primary color | `#7F091C` (dark red) — header bg, story labels |
| Story row bg | `#E8D0D3` (light tint of dark red) |
| Body text | `#4D4D4D` |
| Header font | Open Sans SemiBold, 11pt, white, bold |
| Body font | Open Sans, 9pt |
| Title font | Open Sans Light, 28pt |
| Columns | Story (2.80") · Tasks (7.30") · Owner (2.00") |

## Output Location

`/Users/jorucker/code/tysontransformation/output/`

## REQUIRED: Validate Native Shapes After Every PPTX Generation

**Every PPTX output must be validated before presenting it to the user.**
A slide that embeds a PNG image is not acceptable — all elements must be native PowerPoint shapes.

Run this immediately after saving any `.pptx`:

```bash
python3 - << 'EOF'
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
import sys

path = "output/sprint8_infographic.pptx"   # ← set to the actual output path
prs  = Presentation(path)
slide = prs.slides[0]

pics = [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
total = len(slide.shapes)

print(f"Shapes: {total}  |  Pictures (embedded): {len(pics)}")
if pics:
    print("FAIL — output contains embedded images. Regenerate using native shapes only.")
    sys.exit(1)
else:
    print("PASS — all shapes are native PowerPoint elements.")
EOF
```

**If validation fails:** the script used `slide.shapes.add_picture()` somewhere — find and remove it.
The correct approach is `add_shape()` (rectangles), `add_textbox()` (text), and `add_shape(MSO_AUTO_SHAPE_TYPE.CHEVRON, ...)` (arrows) only.

## Prerequisites

- Python 3.11+
- `python-pptx`: `pip install python-pptx`
- Source MSR deck at `/Users/jorucker/Downloads/tysonsource/` (for logo copy — optional)
