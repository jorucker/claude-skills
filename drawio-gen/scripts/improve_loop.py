#!/usr/bin/env python3
"""
improve_loop.py — Iterative diagram improvement orchestrator.

Two modes:
  --mode goose (default):
    Runs: generate → screenshot → review → emit Goose action plan → repeat.
    Goose reads the plan and edits drawio_builder.py (for systematic/structural fixes).

  --mode mcp:
    Runs: generate → screenshot → review → emit Claude MCP prompt → repeat.
    Claude loads the .drawio via the draw.io MCP, patches XML directly, and exports.
    Best for one-off visual tweaks that don't belong in builder code.

Usage:
    python3 improve_loop.py \\
        --topology /tmp/drawio-test/elevance-topology-v2.json \\
        --output-dir /tmp/drawio-test \\
        --max-iterations 5 \\
        --target-score 75 \\
        [--mode goose|mcp]

The script generates:
  <output-dir>/iteration_N/diagram.drawio
  <output-dir>/iteration_N/screenshot.png     (if screencapture available)
  <output-dir>/iteration_N/review.json
  <output-dir>/iteration_N/goose_plan.md      ← goose mode: Goose edits builder code
  <output-dir>/iteration_N/claude_prompt.md   ← mcp mode: Claude patches XML via MCP
  <output-dir>/improve_loop_summary.md         ← final summary across all iterations
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
SKILL_ROOT = SCRIPTS_DIR.parent


def _run(cmd: list[str], cwd: Path = SCRIPTS_DIR) -> tuple[int, str, str]:
    """Run subprocess, return (returncode, stdout, stderr)."""
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return r.returncode, r.stdout, r.stderr


def _generate(topology: Path, out_drawio: Path) -> bool:
    rc, out, err = _run([
        "python3", str(SCRIPTS_DIR / "generate_diagram.py"),
        "--no-extract",
        "--topology-json", str(topology),
        "--output-dir", str(out_drawio.parent),
        "--out", str(out_drawio),
    ])
    if rc != 0:
        print(f"  [generate] FAILED: {err[:400]}", file=sys.stderr)
        return False
    return True


def _screenshot(drawio_path: Path, png_out: Path) -> bool:
    """
    Try to get a PNG screenshot of the rendered diagram.
    Attempts:
      1. drawio desktop CLI (if installed)
      2. Open file + screencapture (macOS)
    Returns True if PNG was created.
    """
    # Attempt 1: drawio desktop CLI
    drawio_cli_candidates = [
        "/Applications/draw.io.app/Contents/MacOS/draw.io",
        "/usr/local/bin/drawio",
        "drawio",
    ]
    for cli in drawio_cli_candidates:
        rc, _, _ = _run(["which", cli] if cli == "drawio" else ["test", "-x", cli])
        if rc == 0:
            rc2, _, err2 = _run([
                cli, "--export", "--format", "png",
                "--output", str(png_out), str(drawio_path)
            ])
            if rc2 == 0 and png_out.exists():
                print(f"  [screenshot] drawio CLI export → {png_out.name}")
                return True

    # Attempt 2: Open file in draw.io/browser, then screencapture (macOS)
    screencapture = subprocess.run(["which", "screencapture"], capture_output=True).returncode == 0
    if screencapture:
        # Try to open the file — will use registered app or browser
        subprocess.Popen(["open", str(drawio_path)])
        print("  [screenshot] Opened diagram, waiting 5s for render...", flush=True)
        time.sleep(5)
        rc_sc, _, _ = _run(["screencapture", "-x", str(png_out)])
        if rc_sc == 0 and png_out.exists():
            print(f"  [screenshot] Full-screen capture → {png_out.name}")
            return True

    print("  [screenshot] No PNG export method available — structural review only")
    return False


def _build_claude_prompt(review_data: dict, drawio_path: Path,
                          png_path: Path, topology: Path, iteration: int) -> str:
    """Generate a Claude Code + draw.io MCP prompt from review findings."""
    score = review_data.get("score", 0)
    max_score = review_data.get("max_score", 100)
    grade = review_data.get("grade", "?")
    issues = review_data.get("top_issues", [])
    recs = review_data.get("recommendations", [])

    issue_lines = "\n".join(f"  {i + 1}. {iss}" for i, iss in enumerate(issues)) if issues else "  None"
    rec_lines = []
    for rec in recs:
        rec_lines.append(f"  - **{rec.get('type','').upper()}**: {rec.get('description', '')}")
    rec_text = "\n".join(rec_lines) if rec_lines else "  None"

    png_note = (f"A PNG screenshot is at `{png_path}` — view it for visual context."
                if png_path.exists() else "No PNG available — work from the XML only.")

    prompt = f"""# Architecture Diagram Refinement — Claude MCP Task (Iteration {iteration})

**Diagram:** `{drawio_path}`
**Score:** {score}/{max_score} — {grade}
**Topology:** `{topology}`

{png_note}

## Issues identified by review agent

{issue_lines}

## Recommended fixes

{rec_text}

## Your task

Use the draw.io MCP (configured in this Claude Code session at `https://mcp.draw.io/mcp`) to:

1. Load the diagram file: `{drawio_path}`
2. Apply the fixes above by editing the .drawio XML directly:
   - For **service placement** issues: locate the mxCell elements for the named services
     and adjust their x/y coordinates so they fall inside the correct OU container bounds.
   - For **connection routing** issues: add or adjust waypoint arrays in the edge mxCell
     elements so lines route above/around containers rather than through them.
   - For **label/style** issues: update the `value` or `style` attributes on the relevant cells.
3. Save the updated diagram to: `{drawio_path}`
4. Export a PNG to: `{png_path}`

## After editing — validate

Run the review agent to confirm score improved:
```bash
python3 {SCRIPTS_DIR}/review_agent.py \\
  --drawio {drawio_path} \\
  --topology {topology} \\
  [--png {png_path}]
```

Target: score ≥ 75.
"""
    return prompt


def _review(drawio_path: Path, topology: Path, png_path: Path,
            review_json_out: Path, plan_out: Path) -> dict:
    cmd = [
        "python3", str(SCRIPTS_DIR / "review_agent.py"),
        "--drawio", str(drawio_path),
        "--topology", str(topology),
        "--out-json", str(review_json_out),
        "--out-plan", str(plan_out),
        "--quiet",
    ]
    if png_path.exists():
        cmd += ["--png", str(png_path)]
    rc, out, err = _run(cmd)
    if rc != 0:
        print(f"  [review] FAILED: {err[:400]}", file=sys.stderr)
        return {}
    try:
        return json.loads(out.strip().split("\n")[-1])
    except Exception:
        return {}


def main() -> int:
    p = argparse.ArgumentParser(description="Iterative diagram improvement loop.")
    p.add_argument("--topology", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--max-iterations", type=int, default=5)
    p.add_argument("--target-score", type=float, default=75.0)
    p.add_argument("--iteration", type=int, default=None,
                   help="Run a single named iteration (used by Goose/Claude per-loop)")
    p.add_argument("--mode", choices=["goose", "mcp"], default="goose",
                   help="goose: emit Goose action plan to edit builder code; "
                        "mcp: emit Claude prompt to patch .drawio XML via draw.io MCP")
    args = p.parse_args()

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    topology = args.topology

    # Determine which iteration to run
    if args.iteration is not None:
        iterations_to_run = [args.iteration]
    else:
        # Find next iteration number from existing dirs
        existing = sorted([int(d.name.split("_")[1]) for d in output_dir.glob("iteration_*")
                           if d.is_dir() and d.name.split("_")[1].isdigit()], reverse=True)
        next_iter = (existing[0] + 1) if existing else 1
        iterations_to_run = list(range(next_iter, next_iter + 1))  # single iteration; Goose loops

    summary_rows: list[dict] = []

    # Load existing summary if present
    summary_path = output_dir / "improve_loop_summary.md"
    scores_path = output_dir / "scores.json"
    existing_scores: list[dict] = []
    if scores_path.exists():
        existing_scores = json.loads(scores_path.read_text())

    for iteration in iterations_to_run:
        print(f"\n{'='*50}")
        print(f"ITERATION {iteration}")
        print(f"{'='*50}")

        iter_dir = output_dir / f"iteration_{iteration}"
        iter_dir.mkdir(parents=True, exist_ok=True)

        drawio_out = iter_dir / "diagram.drawio"
        png_out = iter_dir / "screenshot.png"
        review_json = iter_dir / "review.json"
        plan_out = iter_dir / ("claude_prompt.md" if args.mode == "mcp" else "goose_plan.md")

        # 1. Generate
        print(f"[1/3] Generating diagram...")
        if not _generate(topology, drawio_out):
            print("Generation failed. Check drawio_builder.py for errors.")
            return 1
        print(f"      → {drawio_out.name} ({drawio_out.stat().st_size // 1024}KB)")

        # 2. Screenshot
        print(f"[2/3] Capturing screenshot...")
        _screenshot(drawio_out, png_out)

        # 3. Review
        print(f"[3/3] Running review agent...")
        review_data = _review(drawio_out, topology, png_out, review_json, plan_out)

        score = review_data.get("score", 0)
        max_score = review_data.get("max_score", 100)
        grade = review_data.get("grade", "?")
        pct = score / max_score * 100 if max_score > 0 else 0

        print(f"\nSCORE: {score:.1f}/{max_score:.0f} ({pct:.0f}%) — {grade}")
        print(f"Top issues:")
        for issue in review_data.get("top_issues", [])[:3]:
            print(f"  • {issue[:100]}")

        row = {"iteration": iteration, "score": score, "max_score": max_score,
               "grade": grade, "pct": pct}
        existing_scores.append(row)
        scores_path.write_text(json.dumps(existing_scores, indent=2))

        # In MCP mode: generate Claude prompt from review data and write alongside Goose plan
        if args.mode == "mcp" and review_data:
            claude_prompt = _build_claude_prompt(review_data, drawio_out, png_out,
                                                 topology, iteration)
            plan_out.write_text(claude_prompt)
            root_prompt = output_dir / "current_claude_prompt.md"
            root_prompt.write_text(claude_prompt)
            print(f"\nClaude MCP prompt: {root_prompt}")
        elif plan_out.exists():
            root_plan = output_dir / "current_goose_plan.md"
            root_plan.write_text(plan_out.read_text())
            print(f"\nGoose action plan: {root_plan}")

        # Check target
        if pct >= args.target_score:
            print(f"\n TARGET REACHED ({pct:.0f}% >= {args.target_score:.0f}%) — loop complete")
            _write_summary(output_dir, existing_scores, topology, drawio_out, args.mode)
            return 0

        print(f"\n Score {pct:.0f}% < target {args.target_score:.0f}% — needs more work")
        if args.mode == "mcp":
            print(f" Claude: open this session, read current_claude_prompt.md,")
            print(f" apply fixes via draw.io MCP, then re-run:")
        else:
            print(f" Goose: read {output_dir}/current_goose_plan.md and apply the code changes,")
            print(f" then re-run:")
        print(f"   python3 improve_loop.py --topology {topology} "
              f"--output-dir {output_dir} --mode {args.mode} --iteration {iteration + 1}")

    _write_summary(output_dir, existing_scores, topology,
                   output_dir / f"iteration_{iterations_to_run[-1]}" / "diagram.drawio",
                   args.mode)
    return 0


def _write_summary(output_dir: Path, scores: list[dict], topology: Path,
                   best_diagram: Path, mode: str = "goose"):
    if not scores:
        return
    best = max(scores, key=lambda x: x["score"])
    lines = [
        "# Improve Loop Summary",
        "",
        f"**Topology:** `{topology.name}`",
        f"**Total iterations:** {len(scores)}",
        f"**Best score:** {best['score']:.1f}/{best['max_score']:.0f} "
        f"({best['pct']:.0f}%) — {best['grade']} (iteration {best['iteration']})",
        "",
        "## Score History",
        "",
        "| Iteration | Score | % | Grade |",
        "|---|---|---|---|",
    ]
    for row in scores:
        lines.append(f"| {row['iteration']} | {row['score']:.1f}/{row['max_score']:.0f} "
                     f"| {row['pct']:.0f}% | {row['grade']} |")

    if mode == "mcp":
        next_steps = [
            "1. Open the best diagram in draw.io (or via Claude chat + draw.io MCP)",
            "2. Review current_claude_prompt.md for remaining issues",
            "3. Ask Claude to apply remaining tweaks via the draw.io MCP",
            "4. Export final PNG for stakeholder pack",
        ]
    else:
        next_steps = [
            "1. Open the best diagram iteration in draw.io",
            "2. Review current_goose_plan.md for remaining issues",
            "3. Apply manual refinements for cross-region connection routing",
            "4. Export final PNG for stakeholder pack",
        ]
    lines += [
        "",
        "## Best Diagram",
        "",
        f"`{best_diagram}`",
        "",
        "## Next Steps",
        "",
    ] + next_steps
    (output_dir / "improve_loop_summary.md").write_text("\n".join(lines))
    print(f"\nSummary written: {output_dir}/improve_loop_summary.md")


if __name__ == "__main__":
    sys.exit(main())
