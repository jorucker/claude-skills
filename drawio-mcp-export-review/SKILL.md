---
name: drawio-mcp-export-review
description: Use when architecture diagrams must be generated/refined by draw.io MCP and exported to PNG for stakeholder review packets. Runs export command, validates output artifacts, and enforces review readiness gates.
---

# Draw.io MCP Export Review

Run draw.io-MCP-based export workflow to produce review-ready diagram images.

## Command

```bash
python3 .claude/skills/drawio-mcp-export-review/scripts/export_diagrams_for_review.py \
  --pack-dir stakeholder-pack \
  --drawio-file stakeholder-pack/generated/architecture.drawio \
  --png-file stakeholder-pack/generated/architecture-diagram.png
```

## How Export Is Configured

Set `DRAWIO_EXPORT_CMD` to a shell template that performs export. It must include `{input}` and `{output}` placeholders.

Example (placeholder only):

```bash
export DRAWIO_EXPORT_CMD='mcp run /path/to/your/drawio_export_server.py --input "{input}" --output "{output}"'
```

This keeps the workflow modular and not tied to a single MCP server implementation.

## Output Validation

- Fails if `architecture.drawio` is missing.
- Fails if export command is not configured.
- Fails if PNG output is missing or empty.
- Writes `stakeholder-pack/review/diagram-export-status.md`.
