#!/usr/bin/env python3
"""
generate_diagram.py — CLI entry point for the drawio-gen skill.

Reads pipeline output docs, extracts topology via Claude API,
generates draw.io XML matching HLCLoudPlatform 3.0 visual conventions,
and optionally runs the built-in diagram assessment team.

Usage:
    python3 generate_diagram.py \
        --output-dir ./output/elevance-2026-03-04 \
        --out stakeholder-pack/generated/architecture.drawio \
        --diagram-type connectivity \
        --review \
        --min-score 75
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

# Make scripts dir importable when run directly
sys.path.insert(0, str(Path(__file__).parent))

from topology_extractor import extract_topology, load_docs, topology_to_json, topology_from_json
from drawio_builder import TopologyLayout


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Generate a draw.io architecture diagram from pipeline output docs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "--output-dir", required=True, type=Path,
        help="Pipeline output directory (contains *.md and requirements_manifest.json)",
    )
    p.add_argument(
        "--out", required=True, type=Path,
        help="Output .drawio file path",
    )
    p.add_argument(
        "--diagram-type",
        default="connectivity",
        choices=["connectivity", "ou-structure", "reference", "full"],
        help="Diagram type to generate (default: connectivity)",
    )
    p.add_argument(
        "--validate-only", action="store_true",
        help="Parse inputs and report topology without generating XML",
    )
    p.add_argument(
        "--no-extract", action="store_true",
        help="Skip Claude API extraction; requires --topology-json",
    )
    p.add_argument(
        "--topology-json", type=Path, default=None,
        help="Path to pre-extracted topology JSON (skips Claude API call)",
    )
    p.add_argument(
        "--save-topology", type=Path, default=None,
        help="Save extracted topology JSON to this path for reuse with --topology-json",
    )

    # Assessment team flags
    p.add_argument(
        "--review", action="store_true",
        help="Run the diagram assessment team after generation and print score + issues",
    )
    p.add_argument(
        "--review-out", type=Path, default=None,
        help="Write assessment JSON to this path (implies --review)",
    )
    p.add_argument(
        "--min-score", type=float, default=0,
        help="Exit with code 2 if assessment score%% is below this threshold (0 = no gate)",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    # ------------------------------------------------------------------
    # 1. Load or extract topology
    # ------------------------------------------------------------------
    if args.no_extract or args.topology_json:
        if not args.topology_json or not args.topology_json.exists():
            print(f"ERROR: --no-extract requires --topology-json pointing to an existing file.", file=sys.stderr)
            return 1
        print(f"Loading topology from {args.topology_json}")
        graph = topology_from_json(args.topology_json)
    else:
        output_dir = args.output_dir
        if not output_dir.is_dir():
            print(f"ERROR: --output-dir '{output_dir}' does not exist or is not a directory.", file=sys.stderr)
            return 1

        docs = load_docs(output_dir, args.diagram_type)
        if not docs:
            print(f"ERROR: No matching docs found in '{output_dir}' for diagram type '{args.diagram_type}'.", file=sys.stderr)
            print("Expected files: connectivity_architecture.md, ou_structure.md, reference_architecture.md", file=sys.stderr)
            return 1

        print(f"Loaded {len(docs)} doc(s): {', '.join(docs.keys())}")
        print(f"Extracting topology via Claude API (model: claude-opus-4-6)...")
        graph = extract_topology(docs, diagram_type=args.diagram_type)
        print(f"Extracted: {len(graph.regions)} region(s), {len(graph.ous)} OU(s), "
              f"{len(graph.accounts)} account(s), {len(graph.vpcs)} VPC(s), "
              f"{len(graph.services)} service(s), {len(graph.connections)} connection(s)")

    # ------------------------------------------------------------------
    # 2. Optionally save topology JSON
    # ------------------------------------------------------------------
    if args.save_topology:
        args.save_topology.parent.mkdir(parents=True, exist_ok=True)
        args.save_topology.write_text(topology_to_json(graph), encoding="utf-8")
        print(f"Topology saved to {args.save_topology}")

    # ------------------------------------------------------------------
    # 3. Validate-only mode — report and exit
    # ------------------------------------------------------------------
    if args.validate_only:
        print("\n--- Topology Summary ---")
        print(f"Title:    {graph.title}")
        print(f"Cloud:    {graph.cloud_provider}")
        print(f"Regions:  {[r.label for r in graph.regions]}")
        print(f"OUs:      {[o.label for o in graph.ous]}")
        print(f"Accounts: {[a.label for a in graph.accounts]}")
        print(f"VPCs:     {[v.label for v in graph.vpcs]}")
        print(f"Services: {[(s.label, s.shape_key) for s in graph.services]}")
        print(f"Edges:    {len(graph.connections)}")
        print(f"Annotations: {len(graph.annotations)}")
        return 0

    # ------------------------------------------------------------------
    # 4. Generate draw.io XML
    # ------------------------------------------------------------------
    print(f"Building diagram ({args.diagram_type})...")
    layout = TopologyLayout(graph, diagram_type=args.diagram_type)
    builder = layout.build()
    xml = builder.to_xml()

    # ------------------------------------------------------------------
    # 5. Write output
    # ------------------------------------------------------------------
    out_path = args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(xml, encoding="utf-8")

    print(f"\nDiagram written: {out_path}")
    print(f"Cells generated: {builder.cell_count()}")
    print(f"\nOpen in draw.io: open '{out_path}' in app.diagrams.net or desktop app")

    # ------------------------------------------------------------------
    # 6. Diagram assessment (--review or --review-out)
    # ------------------------------------------------------------------
    run_review = args.review or args.review_out or args.min_score > 0
    if run_review:
        from review_agent import review as _review

        # Need a topology JSON file on disk for the review agent
        _topo_file: Path | None = args.topology_json or args.save_topology
        _tmp = None
        if _topo_file is None or not _topo_file.exists():
            # Write a temp file from the in-memory graph
            _tmp = tempfile.NamedTemporaryFile(
                suffix=".json", delete=False, mode="w", encoding="utf-8"
            )
            _tmp.write(topology_to_json(graph))
            _tmp.flush()
            _topo_file = Path(_tmp.name)

        print(f"\n{'─'*50}")
        print(f"DIAGRAM ASSESSMENT")
        print(f"{'─'*50}")
        result = _review(out_path, _topo_file)

        if _tmp:
            Path(_tmp.name).unlink(missing_ok=True)

        # Print score summary
        pct = result.overall_score / result.max_score * 100 if result.max_score else 0
        print(f"Score:  {result.overall_score:.0f}/{result.max_score:.0f}  ({pct:.0f}%)  {result.grade}")
        print()
        for c in result.criteria:
            bar = "✓" if c.score >= c.max_score * 0.85 else ("~" if c.score >= c.max_score * 0.5 else "✗")
            print(f"  {bar}  {c.name:<35} {c.score:.0f}/{c.max_score:.0f}")
        if result.top_issues:
            print()
            print("Issues:")
            for issue in result.top_issues[:5]:
                print(f"  • {issue[:110]}")

        # Optionally write assessment JSON
        if args.review_out:
            review_data = {
                "score": result.overall_score,
                "max_score": result.max_score,
                "grade": result.grade,
                "pct": pct,
                "criteria": [
                    {"id": c.id, "name": c.name, "score": c.score,
                     "max_score": c.max_score, "issues": c.issues,
                     "pass_notes": c.pass_notes}
                    for c in result.criteria
                ],
                "top_issues": result.top_issues,
            }
            args.review_out.parent.mkdir(parents=True, exist_ok=True)
            args.review_out.write_text(json.dumps(review_data, indent=2))
            print(f"\nAssessment written: {args.review_out}")

        # Gate check
        if args.min_score > 0 and pct < args.min_score:
            print(f"\nFAIL: score {pct:.0f}% is below --min-score {args.min_score:.0f}%")
            return 2

        print(f"\n{'─'*50}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
