---
name: drawio-gen
description: Generate a production-quality AWS/Azure architecture .drawio diagram from pipeline output documents, matching the visual conventions of the HLCLoudPlatform 3.0 reference — correct AWS4 icons, color palette, nested container hierarchy, and traffic flow annotations. Use when asked to "generate diagram", "create drawio", "build architecture diagram", "visualize the architecture", or "/drawio-gen".
---

# Draw.io Diagram Generator

Generates a `.drawio` XML file from pipeline output documents using the exact style conventions of the HLCLoudPlatform 3.0 reference diagram.

## Project Config

Each project must have `.claude/drawio-gen.config.json` at its root:

```json
{
  "output_dir": "./output/<client>-<date>",
  "diagram_type": "connectivity",
  "min_score": 75
}
```

The skill reads this file to resolve `--output-dir` and default settings. Always check/update this file when a new pipeline output run completes.

## Command

```bash
# Read project config and generate
OUTPUT_DIR=$(python3 -c "import json; c=json.load(open('.claude/drawio-gen.config.json')); print(c['output_dir'])")
DIAGRAM_TYPE=$(python3 -c "import json; c=json.load(open('.claude/drawio-gen.config.json')); print(c.get('diagram_type','connectivity'))")
MIN_SCORE=$(python3 -c "import json; c=json.load(open('.claude/drawio-gen.config.json')); print(c.get('min_score',75))")

# Generate only
python3 ~/.claude/skills/drawio-gen/scripts/generate_diagram.py \
  --output-dir "$OUTPUT_DIR" \
  --out stakeholder-pack/generated/architecture.drawio \
  --diagram-type "$DIAGRAM_TYPE"

# Generate + assess in one pass
python3 ~/.claude/skills/drawio-gen/scripts/generate_diagram.py \
  --output-dir "$OUTPUT_DIR" \
  --out stakeholder-pack/generated/architecture.drawio \
  --diagram-type "$DIAGRAM_TYPE" \
  --review \
  --review-out stakeholder-pack/generated/assessment.json \
  --min-score "$MIN_SCORE"
```

## Arguments

| Argument | Required | Description |
|---|---|---|
| `--output-dir` | Yes | Path to pipeline output directory (contains `*.md` and `requirements_manifest.json`) |
| `--out` | Yes | Output `.drawio` file path |
| `--diagram-type` | No | One of: `connectivity` (default), `ou-structure`, `reference`, `full` |
| `--validate-only` | No | Parse inputs and report topology without generating XML |
| `--no-extract` | No | Skip Claude API extraction; use `--topology-json` instead |
| `--topology-json` | No | Path to pre-extracted topology JSON (skips Claude API call) |
| `--review` | No | Run diagram assessment after generation — prints score + per-criterion breakdown |
| `--review-out` | No | Write assessment JSON to this path (implies `--review`) |
| `--min-score` | No | Exit code 2 if score% is below threshold (default: 0 = report only, no gate) |

## Assessment Criteria

The built-in reviewer scores 8 criteria against `references/best_practices.json`:

| Criterion | Max | What it checks |
|---|---|---|
| Hierarchy Clarity | 15 | Container nesting, no empty OU boxes, reasonable diagram width |
| Label Readability | 12 | Label length ≤16 chars, icon sizing |
| Connection Routing | 15 | Icon-only connections, edge count, orthogonal style, zero excess crossings |
| Empty Container Handling | 10 | Empty OUs hidden or collapsed |
| Service Placement | 10 | Network services inside Network OU, not at region level |
| Visual Balance | 10 | Diagram width, DR regions on row 2 |
| Color Semantics | 10 | Security=red, network=purple, multiple edge styles |
| Title and Context | 5 | Meaningful title, annotations present |

Cross-cloud and external (internet/user) connections that inherently must cross container boundaries are **exempt** from crossing penalties — only avoidable same-cloud crossings count against the score.

## Diagram Types

| Type | Source Docs Used | What It Shows |
|---|---|---|
| `connectivity` | connectivity_architecture.md | DX, TGW, NGFW, WAF, peering, traffic flows |
| `ou-structure` | ou_structure.md | OU hierarchy, account tiers, SCP zones |
| `reference` | reference_architecture.md | Full tenant, all OUs, key services |
| `full` | All docs | Complete platform: connectivity + OU + security zones |

## Integration with Export

Pipe the output into the existing export skill for PNG:

```bash
OUTPUT_DIR=$(python3 -c "import json; c=json.load(open('.claude/drawio-gen.config.json')); print(c['output_dir'])")
DIAGRAM_TYPE=$(python3 -c "import json; c=json.load(open('.claude/drawio-gen.config.json')); print(c.get('diagram_type','connectivity'))")

python3 ~/.claude/skills/drawio-gen/scripts/generate_diagram.py \
  --output-dir "$OUTPUT_DIR" \
  --out stakeholder-pack/generated/architecture.drawio \
  --diagram-type "$DIAGRAM_TYPE"

python3 ~/.claude/skills/drawio-mcp-export-review/scripts/export_diagrams_for_review.py \
  --pack-dir stakeholder-pack \
  --drawio-file stakeholder-pack/generated/architecture.drawio \
  --png-file stakeholder-pack/generated/architecture-diagram.png
```

## Configuration / Prerequisites

- Python 3.11+
- `ANTHROPIC_API_KEY` env var or keychain entry (used by topology extractor)
- `anthropic` Python package: `pip install anthropic`
- Pipeline output directory must contain at minimum `requirements_manifest.json`
- For `full` diagram type, all 13 pipeline output `.md` files should be present
- `.claude/drawio-gen.config.json` must exist in the project root

## References

- Style catalog: `~/.claude/skills/drawio-gen/references/style_catalog.json`
- Spec: `Operations/Draw.io Diagram Generation Skill Spec.md` in Obsidian vault
- Reference diagram: `/Users/jorucker/Downloads/HLCLoudPlatform3.0.drawio`
