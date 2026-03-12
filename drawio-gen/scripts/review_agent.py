#!/usr/bin/env python3
"""
review_agent.py — Architecture diagram quality reviewer.

Analyzes a generated .drawio XML file against architecture diagram best practices.
Returns structured JSON: overall score, per-criterion scores, specific code-level
improvement recommendations that the improve_loop or Goose can act on.

Modes:
  1. Structural only: --drawio + --topology  (fast, no API call)
  2. Visual review:   --drawio + --topology + --png  (Claude vision, requires API)

Usage:
    python3 review_agent.py --drawio /tmp/diagram.drawio --topology /tmp/topology.json
    python3 review_agent.py --drawio /tmp/diagram.drawio --topology /tmp/topology.json --png /tmp/shot.png
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree as ET
import base64

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class CriterionResult:
    id: str
    name: str
    score: float
    max_score: float
    issues: list[str] = field(default_factory=list)
    pass_notes: list[str] = field(default_factory=list)

@dataclass
class CodeRecommendation:
    type: str           # "constant", "filter", "placement", "style", "suppress"
    description: str    # human-readable instruction for Goose
    file: str = "drawio_builder.py"
    details: dict = field(default_factory=dict)

@dataclass
class ReviewResult:
    overall_score: float
    max_score: float
    grade: str
    criteria: list[CriterionResult] = field(default_factory=list)
    top_issues: list[str] = field(default_factory=list)
    recommendations: list[CodeRecommendation] = field(default_factory=list)
    goose_action_plan: str = ""

# ---------------------------------------------------------------------------
# Structural analyzer — parses drawio XML geometry
# ---------------------------------------------------------------------------

class DiagramStructure:
    """Parse drawio XML and topology JSON into analyzable structures."""

    def __init__(self, drawio_path: Path, topology_path: Path):
        self.drawio_path = drawio_path
        self.topology_path = topology_path
        self._cells: dict[str, dict] = {}
        self._edges: list[dict] = []
        self._topology: dict = {}
        self._parse()

    def _parse(self):
        tree = ET.parse(self.drawio_path)
        root = tree.getroot()
        for cell in root.iter("mxCell"):
            cid = cell.get("id", "")
            if not cid or cid in ("0", "1"):
                continue
            geo = cell.find("mxGeometry")
            is_edge = cell.get("edge") == "1"
            if is_edge:
                self._edges.append({
                    "id": cid,
                    "source": cell.get("source", ""),
                    "target": cell.get("target", ""),
                    "style": cell.get("style", ""),
                    "label": cell.get("value", ""),
                })
            else:
                x = float(geo.get("x", 0)) if geo is not None else 0
                y = float(geo.get("y", 0)) if geo is not None else 0
                w = float(geo.get("width", 0)) if geo is not None else 0
                h = float(geo.get("height", 0)) if geo is not None else 0
                self._cells[cid] = {
                    "id": cid,
                    "label": cell.get("value", ""),
                    "style": cell.get("style", ""),
                    "x": x, "y": y, "w": w, "h": h,
                    "right": x + w, "bottom": y + h,
                }
        self._topology = json.loads(self.topology_path.read_text())

    def all_cells(self) -> list[dict]:
        return list(self._cells.values())

    def all_edges(self) -> list[dict]:
        return list(self._edges)

    def topology(self) -> dict:
        return self._topology

    def cell(self, cid: str) -> Optional[dict]:
        return self._cells.get(cid)

    def icon_cells(self) -> list[dict]:
        """Service icon cells — identified by small size (w ≤ 60) rather than style matching."""
        return [c for c in self._cells.values() if c["w"] <= 60 and c["h"] <= 60]

    def container_cells(self) -> list[dict]:
        """Container cells (region, OU, account, VPC, subnet) — large boxes."""
        return [c for c in self._cells.values() if c["w"] > 60]

    def canvas_bounds(self) -> tuple[float, float, float, float]:
        """Return (min_x, min_y, max_x, max_y) of all content."""
        xs = [c["x"] for c in self._cells.values()] + [c["right"] for c in self._cells.values()]
        ys = [c["y"] for c in self._cells.values()] + [c["bottom"] for c in self._cells.values()]
        return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------------------
# Structural checks
# ---------------------------------------------------------------------------

def check_hierarchy_clarity(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="hierarchy_clarity", name="Hierarchy Clarity",
                              score=0, max_score=15)
    score = 15
    containers = ds.container_cells()
    topo = ds.topology()

    # Check 1: Are all expected container levels present?
    expected_levels = ["region", "ou", "account", "vpc"]
    levels_found = set()
    for c in containers:
        s = c["style"]
        if "dashed=1" in s and c["w"] > 200:
            levels_found.add("region")
        elif "fontSize=12" in s and c["w"] > 100:
            levels_found.add("ou")
        elif "fontSize=10" in s and c["h"] > 80:
            levels_found.add("account")
    if len(levels_found) >= 2:
        result.pass_notes.append("Multiple hierarchy levels present")
    else:
        score -= 5
        result.issues.append("Fewer than expected hierarchy levels visible")

    # Check 2: Empty containers — look at actual rendered XML, not topology
    # If empty OUs are skipped in layout, they won't appear as cells
    rendered_cell_ids = set(ds._cells.keys())
    svc_by_container: dict[str, list] = {}
    for s in topo.get("services", []):
        svc_by_container.setdefault(s.get("container_id", ""), []).append(s)
    accts_by_ou: dict[str, list] = {}
    for a in topo.get("accounts", []):
        accts_by_ou.setdefault(a.get("ou_id", ""), []).append(a)

    # Only flag OUs that ARE rendered AND have no children
    empty_rendered_ous = [
        o for o in topo.get("ous", [])
        if o["id"] in rendered_cell_ids
        and not svc_by_container.get(o["id"])
        and not accts_by_ou.get(o["id"])
    ]
    if empty_rendered_ous:
        score -= 4
        result.issues.append(
            f"Empty OUs rendered as full-size boxes: {[o['label'] for o in empty_rendered_ous[:4]]}. "
            f"Should be collapsed to minimal height or hidden."
        )
    else:
        result.pass_notes.append("Empty OUs correctly hidden or absent from diagram")

    # Check 3: Diagram total width — should be reasonable
    min_x, _, max_x, _ = ds.canvas_bounds()
    total_w = max_x - min_x
    if total_w > 5000:
        score -= 3
        result.issues.append(
            f"Diagram total width {total_w:.0f}px is very wide — will require heavy horizontal "
            f"scrolling. Consider stacking DR regions vertically or collapsing empty OUs."
        )
    elif total_w < 3000:
        result.pass_notes.append(f"Diagram width {total_w:.0f}px is reasonable")

    result.score = max(0, score)
    return result


def check_label_readability(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="label_readability", name="Label Readability",
                              score=0, max_score=12)
    score = 12
    icons = ds.icon_cells()

    # Check label length
    long_labels = [c for c in icons if len(c["label"]) > 18]
    if long_labels:
        score -= 3
        result.issues.append(
            f"{len(long_labels)} icon(s) have labels > 18 chars: "
            f"{[c['label'] for c in long_labels[:3]]}. Use _truncate() abbreviations."
        )

    # Check icon slot sizing — icon w should be ~40px
    oversized = [c for c in icons if c["w"] > 60 or c["h"] > 60]
    if oversized:
        score -= 2
        result.issues.append(f"{len(oversized)} icon(s) oversized (w/h > 60px)")

    if score >= 10:
        result.pass_notes.append("Labels reasonably short, icons correctly sized")

    result.score = max(0, score)
    return result


def _build_svc_cloud_map(ds: DiagramStructure) -> dict[str, str]:
    """Return {svc_cell_id: cloud_name} by tracing container hierarchy from topology."""
    topo = ds.topology()
    region_cloud: dict[str, str] = {r["id"]: r.get("cloud", "") for r in topo.get("regions", [])}
    ou_to_region: dict[str, str] = {o["id"]: o.get("region_id", "") for o in topo.get("ous", [])}
    acct_to_ou: dict[str, str] = {a["id"]: a.get("ou_id", "") for a in topo.get("accounts", [])}
    vpc_to_acct: dict[str, str] = {v["id"]: v.get("account_id", "") for v in topo.get("vpcs", [])}

    result: dict[str, str] = {}
    for svc in topo.get("services", []):
        cid = svc.get("container_id", "")
        cloud = ""
        if cid in region_cloud:
            cloud = region_cloud[cid]
        elif cid in ou_to_region:
            cloud = region_cloud.get(ou_to_region[cid], "")
        elif cid in acct_to_ou:
            cloud = region_cloud.get(ou_to_region.get(acct_to_ou[cid], ""), "")
        elif cid in vpc_to_acct:
            acct_id = vpc_to_acct[cid]
            cloud = region_cloud.get(ou_to_region.get(acct_to_ou.get(acct_id, ""), ""), "")
        result[svc["id"]] = cloud
    return result


def _expected_crossing_edge_ids(ds: DiagramStructure) -> set[str]:
    """
    Return edge cell IDs whose container crossings are structurally unavoidable:
    1. Cross-cloud connections (AWS ↔ Azure, on-prem ↔ AWS, etc.)
    2. Connections to external entities (internet_cloud, end_user) that sit outside
       all containers — any line from inside the tenant to these must cross the tenant box.
    """
    svc_cloud = _build_svc_cloud_map(ds)
    # Build shape_key lookup from topology
    topo = ds.topology()
    svc_shape: dict[str, str] = {s["id"]: s.get("shape_key", "") for s in topo.get("services", [])}
    EXTERNAL_SHAPES = {"internet_cloud", "end_user"}

    icon_ids = {c["id"] for c in ds.icon_cells()}
    exempt: set[str] = set()
    for edge in ds.all_edges():
        if edge["source"] not in icon_ids or edge["target"] not in icon_ids:
            continue
        # Exempt cross-cloud edges
        src_cloud = svc_cloud.get(edge["source"], "")
        tgt_cloud = svc_cloud.get(edge["target"], "")
        if src_cloud and tgt_cloud and src_cloud != tgt_cloud:
            exempt.add(edge["id"])
            continue
        # Exempt edges to/from external icons (internet_cloud, end_user)
        src_shape = svc_shape.get(edge["source"], "")
        tgt_shape = svc_shape.get(edge["target"], "")
        if src_shape in EXTERNAL_SHAPES or tgt_shape in EXTERNAL_SHAPES:
            exempt.add(edge["id"])
    return exempt


def check_connection_routing(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="connection_routing", name="Connection Routing",
                              score=0, max_score=15)
    score = 15
    edges = ds.all_edges()
    cells = ds.all_cells()
    cell_ids = {c["id"] for c in cells}
    icon_ids = {c["id"] for c in ds.icon_cells()}

    # Check 1: Connections to containers (bad)
    container_targeted = [e for e in edges
                          if e["source"] in cell_ids and e["source"] not in icon_ids
                          or e["target"] in cell_ids and e["target"] not in icon_ids]
    if container_targeted:
        score -= 6
        result.issues.append(
            f"{len(container_targeted)} edge(s) connect to containers (not icons). "
            "Filter to icon-only connections."
        )
    else:
        result.pass_notes.append("All connections between service icons only")

    # Check 2: Edge count — too many creates clutter
    if len(edges) > 20:
        score -= 3
        result.issues.append(
            f"{len(edges)} connections — diagram may be cluttered. "
            "Keep only inter-region/inter-cloud gateway flows."
        )
    elif len(edges) > 0:
        result.pass_notes.append(f"{len(edges)} connections — acceptable count")
    else:
        result.issues.append("No connections drawn — connectivity diagram should show traffic flows")
        score -= 4

    # Check 3: Routing style — orthogonal (right-angle) is preferred
    curved_edges = [e for e in edges if "curved=1" in e["style"]]
    if curved_edges:
        score -= 2
        result.issues.append(
            f"{len(curved_edges)} edge(s) use curved style — switch to "
            "edgeStyle=orthogonalEdgeStyle in style_catalog.json for clean 90-degree routing."
        )
    elif edges:
        result.pass_notes.append("Orthogonal right-angle routing active")

    # Check 4: Geometric crossing detection with expected-crossing awareness.
    # Cross-cloud connections (AWS ↔ Azure, on-prem ↔ cloud) MUST traverse
    # intermediate container boundaries — all their crossings are exempt.
    # Only crossings from same-cloud connections count against the score.
    all_crossings = _find_crossing_edges(ds)
    exempt_edge_ids = _expected_crossing_edge_ids(ds)

    exempt_crossings = [(eid, elabel, clabel) for eid, elabel, clabel in all_crossings
                        if eid in exempt_edge_ids]
    excess_crossings = [(eid, elabel, clabel) for eid, elabel, clabel in all_crossings
                        if eid not in exempt_edge_ids]

    exempt_edge_count = len({eid for eid, _, _ in exempt_crossings})
    excess_unique_edges = len({eid for eid, _, _ in excess_crossings})

    if not all_crossings:
        result.pass_notes.append("No container crossings detected")
    elif not excess_crossings:
        result.pass_notes.append(
            f"{len(all_crossings)} crossing pair(s), all from {exempt_edge_count} "
            f"required cross-cloud connection(s) — routed above boundary via waypoints, exempt"
        )
    else:
        score -= min(5, excess_unique_edges)
        examples = excess_crossings[:3]
        result.issues.append(
            f"{len(excess_crossings)} avoidable crossing pair(s) across {excess_unique_edges} "
            f"connection(s) (plus {len(exempt_crossings)} exempt cross-cloud crossings): "
            + "; ".join(f"'{elabel}' crosses '{clabel}'" for _, elabel, clabel in examples)
            + ". Route these connections outside diagram or suppress."
        )

    result.score = max(0, score)
    return result


def _segments_intersect(ax1: float, ay1: float, ax2: float, ay2: float,
                         bx1: float, by1: float, bx2: float, by2: float) -> bool:
    """Return True if segment A intersects segment B."""
    d1x, d1y = ax2 - ax1, ay2 - ay1
    d2x, d2y = bx2 - bx1, by2 - by1
    cross = d1x * d2y - d1y * d2x
    if abs(cross) < 1e-10:
        return False  # parallel / collinear
    t = ((bx1 - ax1) * d2y - (by1 - ay1) * d2x) / cross
    u = ((bx1 - ax1) * d1y - (by1 - ay1) * d1x) / cross
    return 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0


def _line_crosses_rect(x1: float, y1: float, x2: float, y2: float,
                        rx: float, ry: float, rw: float, rh: float) -> bool:
    """Return True if line segment crosses through rectangle (not just touches corner)."""
    left, right = rx, rx + rw
    top, bottom = ry, ry + rh
    return (
        _segments_intersect(x1, y1, x2, y2, left, top, right, top) or
        _segments_intersect(x1, y1, x2, y2, right, top, right, bottom) or
        _segments_intersect(x1, y1, x2, y2, right, bottom, left, bottom) or
        _segments_intersect(x1, y1, x2, y2, left, bottom, left, top)
    )


def _point_in_rect(px: float, py: float, rx: float, ry: float,
                    rw: float, rh: float) -> bool:
    return rx <= px <= rx + rw and ry <= py <= ry + rh


def _find_crossing_edges(ds: DiagramStructure) -> list[tuple[str, str, str]]:
    """
    Return list of (edge_id, edge_label, container_label) tuples where a connection
    (approximated as straight segment between source/target icon centroids) passes
    through a container where neither endpoint lives.
    """
    icon_map = {c["id"]: c for c in ds.icon_cells()}
    containers = [c for c in ds.container_cells() if c["w"] > 100]  # skip tiny subnet rows

    crossings: list[tuple[str, str, str]] = []
    for edge in ds.all_edges():
        src = icon_map.get(edge["source"])
        tgt = icon_map.get(edge["target"])
        if not src or not tgt:
            continue

        sx = src["x"] + src["w"] / 2
        sy = src["y"] + src["h"] / 2
        tx = tgt["x"] + tgt["w"] / 2
        ty = tgt["y"] + tgt["h"] / 2

        for container in containers:
            rx, ry, rw, rh = container["x"], container["y"], container["w"], container["h"]
            if _point_in_rect(sx, sy, rx, ry, rw, rh):
                continue
            if _point_in_rect(tx, ty, rx, ry, rw, rh):
                continue
            if _line_crosses_rect(sx, sy, tx, ty, rx, ry, rw, rh):
                crossings.append((edge["id"], edge["label"] or edge["id"],
                                  container["label"] or container["id"]))

    return crossings


def check_empty_containers(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="empty_container_handling", name="Empty Container Handling",
                              score=0, max_score=10)
    score = 10
    topo = ds.topology()

    svc_by_container = {}
    for s in topo.get("services", []):
        svc_by_container.setdefault(s.get("container_id", ""), []).append(s)

    accts_by_ou = {}
    for a in topo.get("accounts", []):
        accts_by_ou.setdefault(a.get("ou_id", ""), []).append(a)

    # Only penalise OUs that are actually rendered in the XML
    rendered_cell_ids = set(ds._cells.keys())
    empty_rendered_ous = [
        o for o in topo.get("ous", [])
        if o["id"] in rendered_cell_ids
        and not svc_by_container.get(o["id"])
        and not accts_by_ou.get(o["id"])
    ]

    if empty_rendered_ous:
        n = len(empty_rendered_ous)
        score -= min(8, n * 2)
        result.issues.append(
            f"{n} empty OU(s) rendered as full boxes: {[o['label'] for o in empty_rendered_ous]}. "
            "Fix: In _place_region_contents(), skip OUs with no children. "
            "Or collapse them to MIN_EMPTY_OU_H = 40px with italic placeholder label."
        )
    else:
        result.pass_notes.append("Empty OUs correctly hidden — not rendered in diagram")

    result.score = max(0, score)
    return result


def check_service_placement(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="service_placement", name="Service Placement Correctness",
                              score=0, max_score=10)
    score = 10
    topo = ds.topology()

    # Network services should be in an OU with 'network' in the id
    network_shape_keys = {"transit_gateway", "direct_connect", "vpn_gateway", "route53", "waf"}
    misplaced = []
    for svc in topo.get("services", []):
        if svc.get("shape_key") in network_shape_keys:
            cid = svc.get("container_id", "")
            # Should be in an OU, VPC, or on-prem — NOT directly in a region
            region_ids = {r["id"] for r in topo.get("regions", [])}
            if cid in region_ids and cid != "on-prem":
                misplaced.append(svc["label"])

    if misplaced:
        score -= 5
        result.issues.append(
            f"Network services at region level (should be inside Network OU): {misplaced[:4]}. "
            "Update topology JSON: set container_id to the network OU id."
        )
    else:
        result.pass_notes.append("Network services correctly placed inside OUs")

    result.score = max(0, score)
    return result


def check_visual_balance(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="visual_balance", name="Visual Balance",
                              score=0, max_score=10)
    score = 10
    topo = ds.topology()

    # Check if diagram is excessively wide
    _, _, max_x, _ = ds.canvas_bounds()
    min_x, _, _, _ = ds.canvas_bounds()
    width = max_x - min_x

    if width > 6000:
        score -= 5
        result.issues.append(
            f"Diagram is {width:.0f}px wide — extremely wide, requires heavy scrolling. "
            "Stack DR regions vertically below primary, or reduce empty OU widths."
        )
    elif width > 4000:
        score -= 2
        result.issues.append(f"Diagram is {width:.0f}px wide — somewhat wide.")

    # Check region count — should not all be in a single row if > 4
    cloud_regions = [r for r in topo.get("regions", []) if r.get("cloud") != "on-prem"]
    if len(cloud_regions) > 4:
        score -= 3
        result.issues.append(
            f"{len(cloud_regions)} cloud regions in a single row. "
            "Consider stacking DR/secondary regions on a second row."
        )
    else:
        result.pass_notes.append(f"{len(cloud_regions)} cloud regions — manageable in one row")

    result.score = max(0, score)
    return result


def check_color_semantics(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="color_semantics", name="Color Semantics",
                              score=0, max_score=10)
    score = 10
    topo = ds.topology()

    # Check that security services would render in red
    security_keys = {"network_firewall", "waf", "guardduty", "kms", "shield"}
    network_keys = {"transit_gateway", "direct_connect", "vpn_gateway", "route53"}

    # We check the style_catalog indirectly via shape_key presence
    security_svcs = [s for s in topo.get("services", []) if s.get("shape_key") in security_keys]
    network_svcs = [s for s in topo.get("services", []) if s.get("shape_key") in network_keys]

    if security_svcs:
        result.pass_notes.append(f"{len(security_svcs)} security service(s) will render red")
    if network_svcs:
        result.pass_notes.append(f"{len(network_svcs)} network service(s) will render purple")

    # Check edge color variety
    edges = ds.all_edges()
    edge_styles = {e["style"] for e in edges}
    if len(edge_styles) <= 1 and len(edges) > 3:
        score -= 4
        result.issues.append(
            "All connections use the same edge style. Connectivity diagrams should use "
            "security_red for inspection paths, data_blue for replication, standard for routing."
        )
    elif len(edge_styles) > 1:
        result.pass_notes.append(f"Multiple edge styles used ({len(edge_styles)} distinct styles)")

    result.score = max(0, score)
    return result


def check_title_and_context(ds: DiagramStructure) -> CriterionResult:
    result = CriterionResult(id="title_and_context", name="Title and Context",
                              score=0, max_score=5)
    score = 5
    topo = ds.topology()

    title = topo.get("title", "")
    if title and title != "Cloud Platform Architecture":
        result.pass_notes.append(f"Diagram has meaningful title: '{title}'")
    else:
        score -= 2
        result.issues.append("Diagram title is generic. Set title in topology JSON.")

    annotations = topo.get("annotations", [])
    if annotations:
        result.pass_notes.append(f"{len(annotations)} annotation(s) present")
    else:
        score -= 2
        result.issues.append(
            "No annotations. Add flow callouts below the diagram for key traffic paths."
        )

    result.score = max(0, score)
    return result


# ---------------------------------------------------------------------------
# Vision review via Claude API (optional)
# ---------------------------------------------------------------------------

def _vision_review(drawio_path: Path, topology_path: Path, png_path: Path,
                    best_practices: dict) -> dict:
    """Call Claude API with vision to get qualitative review of the rendered diagram."""
    import sys
    script_dir = Path(__file__).parent
    sys.path.insert(0, str(script_dir))
    from topology_extractor import _resolve_anthropic_client

    client = _resolve_anthropic_client()

    bp_summary = "\n".join(
        f"- {c['name']}: {c['description']}"
        for c in best_practices["scoring_rubric"]
    )

    png_data = base64.standard_b64encode(png_path.read_bytes()).decode()

    prompt = f"""You are an expert cloud architecture diagram reviewer.

Review this architecture diagram screenshot against these best practices:
{bp_summary}

Provide a concise assessment covering:
1. What looks good (2-3 bullets)
2. Top 3-5 visual issues you can see
3. Specific layout recommendations (e.g., "reduce width of empty Core OU box", "route SD-WAN connection above tenant box")

Be specific and actionable. Focus on visual/layout issues visible in the screenshot."""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png_data}},
                {"type": "text", "text": prompt}
            ]
        }]
    )
    return {"vision_feedback": response.content[0].text}


# ---------------------------------------------------------------------------
# Scoring + recommendation generation
# ---------------------------------------------------------------------------

GRADE_MAP = [(90, "A — Excellent"), (75, "B — Good"), (60, "C — Acceptable"),
             (40, "D — Needs Work"), (0, "F — Poor")]


def _grade(score: float, max_score: float) -> str:
    pct = (score / max_score * 100) if max_score > 0 else 0
    for threshold, label in GRADE_MAP:
        if pct >= threshold:
            return label
    return "F — Poor"


def _build_recommendations(criteria: list[CriterionResult], topo: dict) -> list[CodeRecommendation]:
    recs: list[CodeRecommendation] = []

    scores_by_id = {c.id: c for c in criteria}

    # Empty containers → highest priority
    ec = scores_by_id.get("empty_container_handling")
    if ec and ec.score < ec.max_score:
        recs.append(CodeRecommendation(
            type="filter",
            description=(
                "SKIP EMPTY OUs: In drawio_builder.py _place_region_contents(), "
                "add: ous = [o for o in ous if _has_content(g, o.id)] before the OU loop. "
                "Add helper: def _has_content(g, ou_id): "
                "return any(s.container_id == ou_id for s in g.services) "
                "or any(a.ou_id == ou_id for a in g.accounts)"
            ),
            details={"criterion": "empty_container_handling"}
        ))

    # Connection routing issues
    cr = scores_by_id.get("connection_routing")
    if cr and cr.score < cr.max_score * 0.7:
        recs.append(CodeRecommendation(
            type="style",
            description=(
                "REDUCE CONNECTIONS: In drawio_builder.py build(), limit connections to "
                "intra-region or explicitly cross-cloud (SD-WAN, DX, VPN). "
                "Add: SKIP_INTRA_VPC_CONNECTIONS = True and filter "
                "conn for conn in g.connections where both endpoints are in different OUs."
            ),
            details={"criterion": "connection_routing"}
        ))

    # Visual balance — diagram too wide
    vb = scores_by_id.get("visual_balance")
    if vb and vb.score < vb.max_score * 0.7:
        cloud_regions = [r for r in topo.get("regions", []) if r.get("cloud") != "on-prem"]
        if len(cloud_regions) > 3:
            recs.append(CodeRecommendation(
                type="layout",
                description=(
                    f"STACK REGIONS VERTICALLY: {len(cloud_regions)} cloud regions in one row "
                    "makes diagram too wide. In TopologyLayout.build(), split cloud_regions into "
                    "primary_row (primary role) and secondary_row (dr/secondary role). "
                    "Place secondary_row below primary_row with REGION_ROW_GAP = 60."
                ),
                details={"criterion": "visual_balance", "region_count": len(cloud_regions)}
            ))

    # Service placement
    sp = scores_by_id.get("service_placement")
    if sp and sp.score < sp.max_score:
        recs.append(CodeRecommendation(
            type="topology",
            description=(
                "FIX SERVICE PLACEMENT: Update topology JSON so network services "
                "(TGW, DX, VPN, Route53, WAF) have container_id pointing to the Network OU, "
                "not the region ID. Check elevance-topology-v2.json."
            ),
            details={"criterion": "service_placement"}
        ))

    return recs


def _build_goose_plan(result: "ReviewResult") -> str:
    lines = [
        f"# Goose Action Plan — Diagram Improvement",
        f"",
        f"**Current score:** {result.overall_score:.1f}/{result.max_score:.0f} ({result.grade})",
        f"",
        f"## Top Issues to Fix (in priority order)",
        "",
    ]
    for i, issue in enumerate(result.top_issues[:6], 1):
        lines.append(f"{i}. {issue}")

    lines += ["", "## Code Changes Required", ""]
    for rec in result.recommendations:
        lines.append(f"### {rec.type.upper()}: {rec.file}")
        lines.append(rec.description)
        lines.append("")

    lines += [
        "## Iteration Instructions for Goose",
        "",
        "1. Apply the code changes above to `drawio_builder.py`",
        "2. Run: `python3 generate_diagram.py --no-extract --topology-json <topo> --out <out>`",
        "3. Open the output .drawio file in draw.io desktop or app.diagrams.net",
        "4. Screenshot and re-run: `python3 review_agent.py --drawio <out> --topology <topo>`",
        "5. Continue until score ≥ 75 (grade B or better)",
        "",
        "## Files to Edit",
        f"- `{Path(__file__).parent}/drawio_builder.py` — layout constants and placement logic",
        f"- `{Path(__file__).parent.parent}/references/style_catalog.json` — edge styles",
        f"- Topology JSON — service container_id assignments",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main review function
# ---------------------------------------------------------------------------

def review(drawio_path: Path, topology_path: Path,
           png_path: Optional[Path] = None) -> ReviewResult:
    bp_path = Path(__file__).parent.parent / "references" / "best_practices.json"
    best_practices = json.loads(bp_path.read_text())

    ds = DiagramStructure(drawio_path, topology_path)
    topo = ds.topology()

    criteria = [
        check_hierarchy_clarity(ds),
        check_label_readability(ds),
        check_connection_routing(ds),
        check_empty_containers(ds),
        check_service_placement(ds),
        check_visual_balance(ds),
        check_color_semantics(ds),
        check_title_and_context(ds),
    ]

    total_score = sum(c.score for c in criteria)
    max_score = sum(c.max_score for c in criteria)

    # Collect all issues, sorted by score deficit
    all_issues = []
    for c in sorted(criteria, key=lambda x: x.score - x.max_score):
        all_issues.extend(c.issues)

    recommendations = _build_recommendations(criteria, topo)
    grade = _grade(total_score, max_score)

    result = ReviewResult(
        overall_score=total_score,
        max_score=max_score,
        grade=grade,
        criteria=criteria,
        top_issues=all_issues[:8],
        recommendations=recommendations,
    )

    # Optional vision pass
    if png_path and png_path.exists():
        try:
            vision = _vision_review(drawio_path, topology_path, png_path, best_practices)
            result.goose_action_plan = _build_goose_plan(result)
            result.goose_action_plan += f"\n\n## Visual Feedback (Claude Vision)\n\n{vision['vision_feedback']}"
        except Exception as e:
            result.goose_action_plan = _build_goose_plan(result)
            result.goose_action_plan += f"\n\n_Vision analysis failed: {e}_"
    else:
        result.goose_action_plan = _build_goose_plan(result)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(description="Review a .drawio diagram against best practices.")
    p.add_argument("--drawio", required=True, type=Path)
    p.add_argument("--topology", required=True, type=Path)
    p.add_argument("--png", type=Path, default=None, help="Optional PNG screenshot for vision review")
    p.add_argument("--out-json", type=Path, default=None, help="Write JSON result to file")
    p.add_argument("--out-plan", type=Path, default=None, help="Write Goose action plan markdown to file")
    p.add_argument("--quiet", action="store_true", help="Only output JSON, no human summary")
    args = p.parse_args()

    result = review(args.drawio, args.topology, args.png)

    # JSON output
    output = {
        "score": result.overall_score,
        "max_score": result.max_score,
        "grade": result.grade,
        "criteria": [
            {
                "id": c.id,
                "name": c.name,
                "score": c.score,
                "max_score": c.max_score,
                "issues": c.issues,
                "pass_notes": c.pass_notes,
            }
            for c in result.criteria
        ],
        "top_issues": result.top_issues,
        "recommendations": [
            {"type": r.type, "description": r.description, "file": r.file}
            for r in result.recommendations
        ],
    }

    if args.out_json:
        args.out_json.write_text(json.dumps(output, indent=2))

    if args.out_plan:
        args.out_plan.write_text(result.goose_action_plan)

    if not args.quiet:
        print(f"\n{'='*60}")
        print(f"DIAGRAM REVIEW — {result.grade}")
        print(f"Score: {result.overall_score:.1f} / {result.max_score:.0f}")
        print(f"{'='*60}\n")
        for c in result.criteria:
            status = "✓" if c.score >= c.max_score * 0.8 else ("~" if c.score >= c.max_score * 0.5 else "✗")
            print(f"  {status} {c.name}: {c.score:.0f}/{c.max_score:.0f}")
            for issue in c.issues:
                print(f"      ! {issue[:100]}")
        print()
        if result.top_issues:
            print("Top issues:")
            for i, issue in enumerate(result.top_issues[:4], 1):
                print(f"  {i}. {issue[:120]}")
        print()
        print(result.goose_action_plan[:2000])

    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
