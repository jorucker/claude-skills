#!/usr/bin/env python3
import argparse
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Export draw.io diagrams for review using configurable command.")
    parser.add_argument("--pack-dir", default="stakeholder-pack")
    parser.add_argument("--drawio-file", default="stakeholder-pack/generated/architecture.drawio")
    parser.add_argument("--png-file", default="stakeholder-pack/generated/architecture-diagram.png")
    args = parser.parse_args()

    pack_dir = Path(args.pack_dir)
    drawio_file = Path(args.drawio_file)
    png_file = Path(args.png_file)
    review_dir = pack_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Diagram Export Status",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
    ]

    if not drawio_file.exists() or drawio_file.stat().st_size == 0:
        lines.append(f"Status: FAILED")
        lines.append(f"- Missing or empty drawio source: {drawio_file}")
        (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        raise SystemExit("Missing drawio source")

    cmd_template = os.environ.get("DRAWIO_EXPORT_CMD", "").strip()
    if not cmd_template:
        lines.append("Status: FAILED")
        lines.append("- DRAWIO_EXPORT_CMD is not set")
        lines.append("- Configure DRAWIO_EXPORT_CMD with {input} and {output} placeholders")
        (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        raise SystemExit("DRAWIO_EXPORT_CMD is not configured")

    if "{input}" not in cmd_template or "{output}" not in cmd_template:
        lines.append("Status: FAILED")
        lines.append("- DRAWIO_EXPORT_CMD must include {input} and {output}")
        (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        raise SystemExit("Invalid DRAWIO_EXPORT_CMD template")

    png_file.parent.mkdir(parents=True, exist_ok=True)
    cmd = cmd_template.format(input=str(drawio_file), output=str(png_file))

    result = subprocess.run(cmd, shell=True, text=True, capture_output=True)
    lines.append(f"Command: {cmd}")
    lines.append(f"Exit code: {result.returncode}")

    if result.stdout.strip():
        lines.append("\n## Stdout")
        lines.append(result.stdout.strip())
    if result.stderr.strip():
        lines.append("\n## Stderr")
        lines.append(result.stderr.strip())

    if result.returncode != 0:
        lines.append("\nStatus: FAILED")
        (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        raise SystemExit("Diagram export command failed")

    if not png_file.exists() or png_file.stat().st_size == 0:
        lines.append("\nStatus: FAILED")
        lines.append(f"- Expected PNG not found or empty: {png_file}")
        (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        raise SystemExit("PNG output missing after export")

    lines.append("\nStatus: SUCCESS")
    lines.append(f"- PNG generated: {png_file}")
    (review_dir / "diagram-export-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Diagram export succeeded: {png_file}")


if __name__ == "__main__":
    main()
