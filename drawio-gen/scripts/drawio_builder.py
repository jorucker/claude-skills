"""
drawio_builder.py — Generate draw.io XML from a TopologyGraph.

Key design: ALL cells use parent="1" with ABSOLUTE coordinates.
This matches the reference diagram (HLCLoudPlatform3.0.drawio) exactly —
containers are overlapping boxes positioned precisely, not draw.io parent-child
vertex relationships. This is the only pattern that renders correctly.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.dom import minidom

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------

CANVAS_X        = 100   # diagram origin x
CANVAS_Y        = 100   # diagram origin y

ICON_W          = 40    # AWS4 icon shape width
ICON_H          = 40    # AWS4 icon shape height
ICON_LABEL_H    = 18    # space below icon for label text
ICON_SLOT_W     = 100   # horizontal slot per icon (icon + label padding)
ICON_SLOT_H     = 70    # vertical slot per icon

PAD             = 20    # general container padding
REGION_HDR      = 28    # region label header height
OU_HDR          = 26    # OU label header height
ACCT_HDR        = 24    # account label header height
VPC_HDR         = 22    # VPC label header height
SUBNET_H        = 18    # single subnet row height
SUBNET_GAP      = 4     # gap between subnet rows
ICON_ROW_H      = ICON_SLOT_H + 10  # row of icons inside a container

REGION_GAP      = 40    # horizontal gap between regions
OU_GAP          = 16    # horizontal gap between OUs
ACCT_GAP        = 16    # horizontal gap between accounts
VPC_GAP         = 12    # horizontal gap between VPCs

MIN_VPC_W       = 180
MIN_ACCT_W      = 220
MIN_OU_W        = 260
MIN_REGION_W    = 320

ANNOT_W         = 240
ANNOT_H         = 80
ANNOT_GAP       = 20

# ---------------------------------------------------------------------------
# Style catalog
# ---------------------------------------------------------------------------

_CATALOG_PATH = Path(__file__).parent.parent / "references" / "style_catalog.json"
_catalog: dict = {}


def _get_catalog() -> dict:
    global _catalog
    if not _catalog:
        _catalog = json.loads(_CATALOG_PATH.read_text())
    return _catalog


def get_shape_style(shape_key: str) -> str:
    c = _get_catalog()
    shape = c["shapes"].get(shape_key)
    return shape["style"] if shape else c["containers"]["generic"]["style"]


def get_container_style(container_type: str) -> str:
    c = _get_catalog()
    ct = c["containers"].get(container_type)
    return ct["style"] if ct else c["containers"]["generic"]["style"]


def get_edge_style(edge_type: str) -> str:
    c = _get_catalog()
    e = c["edges"].get(edge_type)
    return e["style"] if e else c["edges"]["standard"]["style"]


def get_annotation_style(annotation_type: str) -> str:
    c = _get_catalog()
    key = {
        "auth_path": "auth_path_blue",
        "dr_path":   "dr_path_green",
        "warning":   "warning_red",
        "note":      "auth_path_blue",
    }.get(annotation_type, "auth_path_blue")
    return c["annotations"][key]["style"]


# ---------------------------------------------------------------------------
# Cell model
# ---------------------------------------------------------------------------

@dataclass
class Cell:
    id: str
    value: str
    style: str
    x: float = 0
    y: float = 0
    w: float = 120
    h: float = 60
    is_edge: bool = False
    source: str = ""
    target: str = ""
    waypoints: list = field(default_factory=list)  # list of (x, y) for edge routing


# ---------------------------------------------------------------------------
# Builder — all cells at parent="1" with absolute coords
# ---------------------------------------------------------------------------

class DrawioBuilder:
    def __init__(self, title: str = "Architecture Diagram"):
        self.title = title
        self._cells: list[Cell] = []
        self._used_ids: set[str] = set()

    def _uid(self, proposed: str) -> str:
        if proposed not in self._used_ids:
            self._used_ids.add(proposed)
            return proposed
        suffix = 2
        while f"{proposed}-{suffix}" in self._used_ids:
            suffix += 1
        uid = f"{proposed}-{suffix}"
        self._used_ids.add(uid)
        return uid

    def add_container(self, id: str, label: str, container_type: str,
                      x: float, y: float, w: float, h: float) -> str:
        cid = self._uid(id)
        self._cells.append(Cell(id=cid, value=label,
                                style=get_container_style(container_type),
                                x=x, y=y, w=w, h=h))
        return cid

    def add_icon(self, id: str, label: str, shape_key: str,
                 x: float, y: float,
                 w: float = ICON_W, h: float = ICON_H) -> str:
        cid = self._uid(id)
        # Center icon horizontally within its slot; truncate long labels
        short_label = _truncate(label, 16)
        # Offset x so icon is centered in ICON_SLOT_W
        icon_x = x + (ICON_SLOT_W - w) / 2
        self._cells.append(Cell(id=cid, value=short_label,
                                style=get_shape_style(shape_key),
                                x=icon_x, y=y, w=w, h=h))
        return cid

    def add_edge(self, id: str, source: str, target: str,
                 edge_type: str = "standard", label: str = "",
                 waypoints: list | None = None) -> str:
        eid = self._uid(id)
        self._cells.append(Cell(id=eid, value=label,
                                style=get_edge_style(edge_type),
                                is_edge=True, source=source, target=target,
                                waypoints=waypoints or []))
        return eid

    def add_text(self, id: str, value: str, x: float, y: float,
                 w: float = 200, h: float = 30, font_size: int = 9,
                 align: str = "center") -> str:
        tid = self._uid(id)
        style = (f"text;html=1;align={align};verticalAlign=middle;"
                 f"whiteSpace=wrap;rounded=0;fontFamily=Helvetica;"
                 f"fontSize={font_size};fontColor=default;")
        self._cells.append(Cell(id=tid, value=value, style=style,
                                x=x, y=y, w=w, h=h))
        return tid

    def add_annotation(self, id: str, value: str, x: float, y: float,
                       w: float = ANNOT_W, h: float = ANNOT_H,
                       annotation_type: str = "auth_path") -> str:
        aid = self._uid(id)
        self._cells.append(Cell(id=aid, value=value,
                                style=get_annotation_style(annotation_type),
                                x=x, y=y, w=w, h=h))
        return aid

    def add_step_circle(self, id: str, label: str, x: float, y: float,
                        size: float = 20,
                        annotation_type: str = "auth_path") -> str:
        sid = self._uid(id)
        key = {"auth_path": "step_circle_blue",
               "dr_path":   "step_circle_green"}.get(annotation_type, "step_circle_bold")
        style = _get_catalog()["annotations"][key]["style"]
        self._cells.append(Cell(id=sid, value=label, style=style,
                                x=x, y=y, w=size, h=size))
        return sid

    def cell_count(self) -> int:
        return len(self._cells)

    def to_xml(self) -> str:
        catalog = _get_catalog()
        cv = catalog["canvas"]
        mxfile = ET.Element("mxfile", {"host": "app.diagrams.net", "version": "29.6.1"})
        diag = ET.SubElement(mxfile, "diagram", {"name": "Page-1", "id": _short_uuid()})
        model = ET.SubElement(diag, "mxGraphModel", {
            "dx": str(cv["dx"]), "dy": str(cv["dy"]),
            "grid": "1", "gridSize": "10", "guides": "1",
            "tooltips": "1", "connect": "1", "arrows": "1", "fold": "1",
            "page": "1", "pageScale": "1",
            "pageWidth": str(cv["pageWidth"]), "pageHeight": str(cv["pageHeight"]),
            "math": "0", "shadow": "0",
        })
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", {"id": "0"})
        ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

        for cell in self._cells:
            attrs = {"id": cell.id, "value": cell.value, "style": cell.style, "parent": "1"}
            if cell.is_edge:
                attrs.update({"edge": "1", "source": cell.source, "target": cell.target})
                mx = ET.SubElement(root, "mxCell", attrs)
                geo = ET.SubElement(mx, "mxGeometry", {"relative": "1", "as": "geometry"})
                if cell.waypoints:
                    arr = ET.SubElement(geo, "Array", {"as": "points"})
                    for wx, wy in cell.waypoints:
                        ET.SubElement(arr, "mxPoint", {"x": str(wx), "y": str(wy)})
            else:
                attrs["vertex"] = "1"
                mx = ET.SubElement(root, "mxCell", attrs)
                ET.SubElement(mx, "mxGeometry", {
                    "x": str(cell.x), "y": str(cell.y),
                    "width": str(cell.w), "height": str(cell.h),
                    "as": "geometry",
                })
        return _pretty_xml(ET.tostring(mxfile, encoding="unicode"))


# ---------------------------------------------------------------------------
# Size calculator — bottom-up pass
# ---------------------------------------------------------------------------

class Sizer:
    """Compute (w, h) for every topology element bottom-up."""

    def __init__(self, graph):
        self.g = graph

    def vpc(self, vpc) -> tuple[float, float]:
        n_subnets = len(vpc.subnets)
        svc_count = sum(1 for s in self.g.services if s.container_id == vpc.id)
        inner_h = (
            max(n_subnets, 2) * (SUBNET_H + SUBNET_GAP)
            + (ICON_ROW_H if svc_count else 0)
            + PAD
        )
        return (max(MIN_VPC_W, svc_count * (ICON_SLOT_W + 8) + PAD * 2),
                VPC_HDR + PAD + inner_h + PAD)

    def account(self, acct) -> tuple[float, float]:
        vpcs = [v for v in self.g.vpcs if v.account_id == acct.id]
        svc_count = sum(1 for s in self.g.services if s.container_id == acct.id)
        svc_row_h = (ICON_ROW_H + PAD) if svc_count else 0  # services sit ABOVE vpcs
        svc_row_w = svc_count * (ICON_SLOT_W + 8) + PAD * 2 if svc_count else 0
        if vpcs:
            vpc_sizes = [self.vpc(v) for v in vpcs]
            inner_w = sum(w for w, _ in vpc_sizes) + VPC_GAP * (len(vpcs) - 1) + PAD * 2
            inner_h = max(h for _, h in vpc_sizes)
        else:
            inner_w = PAD * 2
            inner_h = 0
        return (max(MIN_ACCT_W, inner_w, svc_row_w),
                ACCT_HDR + PAD + svc_row_h + inner_h + PAD)

    def ou(self, ou) -> tuple[float, float]:
        accounts = [a for a in self.g.accounts if a.ou_id == ou.id
                    and (any(s.container_id == a.id for s in self.g.services)
                         or any(v.account_id == a.id for v in self.g.vpcs))]
        svc_count = sum(1 for s in self.g.services if s.container_id == ou.id)
        svc_row_h = (ICON_ROW_H + PAD) if svc_count else 0  # services sit ABOVE accounts
        svc_row_w = svc_count * (ICON_SLOT_W + 8) + PAD * 2 if svc_count else 0
        if accounts:
            acct_sizes = [self.account(a) for a in accounts]
            inner_w = sum(w for w, _ in acct_sizes) + ACCT_GAP * (len(accounts) - 1) + PAD * 2
            inner_h = max(h for _, h in acct_sizes)
        else:
            inner_w = PAD * 2
            inner_h = 0
        return (max(MIN_OU_W, inner_w, svc_row_w),
                OU_HDR + PAD + svc_row_h + inner_h + PAD)

    def region(self, region) -> tuple[float, float]:
        # Skip empty OUs in size calculation (same filter as placement)
        ous = [o for o in self.g.ous if o.region_id == region.id
               and (any(s.container_id == o.id for s in self.g.services)
                    or any(a.ou_id == o.id for a in self.g.accounts))]
        svc_count = sum(1 for s in self.g.services if s.container_id == region.id)
        svc_row_h = (ICON_ROW_H + PAD) if svc_count else 0  # services sit ABOVE OUs
        svc_row_w = svc_count * (ICON_SLOT_W + 8) + PAD * 2 if svc_count else 0
        if ous:
            ou_sizes = [self.ou(o) for o in ous]
            inner_w = sum(w for w, _ in ou_sizes) + OU_GAP * (len(ous) - 1) + PAD * 2
            inner_h = max(h for _, h in ou_sizes)
        else:
            inner_w = PAD * 2
            inner_h = 0
        return (max(MIN_REGION_W, inner_w, svc_row_w),
                REGION_HDR + PAD + svc_row_h + inner_h + PAD)


# ---------------------------------------------------------------------------
# Layout engine — top-down absolute coordinate placement
# ---------------------------------------------------------------------------

class TopologyLayout:
    """
    Two-pass layout:
      1. Sizer computes (w, h) bottom-up for every element
      2. Placer assigns absolute (x, y) top-down, emitting cells with parent="1"
    """

    def __init__(self, graph, diagram_type: str = "connectivity"):
        self.g = graph
        self.diagram_type = diagram_type
        self.builder = DrawioBuilder(title=graph.title)
        self.sizer = Sizer(graph)
        self._id_map: dict[str, str] = {}   # topology_id → builder cell_id

    def build(self) -> DrawioBuilder:
        b = self.builder
        g = self.g
        sizer = self.sizer

        # ── Separate on-prem region from cloud regions ────────────────────
        onprem_regions = [r for r in g.regions if r.cloud == "on-prem"]
        cloud_regions  = [r for r in g.regions if r.cloud != "on-prem"]

        # ── Compute total canvas width needed ─────────────────────────────
        # On-prem (left) + Internet icon + tenant (cloud regions)
        onprem_w = 200 if onprem_regions else 0
        internet_col_w = ICON_SLOT_W + 30 if onprem_w else 0  # gap for Internet icon

        total_cloud_w = sum(sizer.region(r)[0] + REGION_GAP for r in cloud_regions)
        tenant_canvas_x = CANVAS_X + onprem_w + (REGION_GAP if onprem_w else 0) + internet_col_w

        # ── On-premises block (left of tenant) ───────────────────────────
        op_y = CANVAS_Y + 140
        op_h = 180
        if onprem_regions:
            op_id = b.add_container(
                "on-prem", g.on_prem_label, "ou",
                CANVAS_X, op_y, onprem_w, op_h,
            )
            self._id_map["on-prem"] = op_id
            # Services inside on-prem
            op_svc_x = CANVAS_X + PAD
            op_svc_y = op_y + OU_HDR + PAD
            for svc in g.services:
                if svc.container_id == "on-prem":
                    sid = b.add_icon(svc.id, svc.label, svc.shape_key, op_svc_x, op_svc_y)
                    self._id_map[svc.id] = sid
                    op_svc_x += ICON_SLOT_W + 8

        # ── Internet cloud icon (between on-prem and tenant) ─────────────
        internet_svcs = [s for s in g.services if s.shape_key == "internet_cloud"]
        int_x = CANVAS_X + onprem_w + (REGION_GAP if onprem_w else 0)
        int_y = op_y + (op_h // 2) - ICON_H // 2
        for svc in internet_svcs:
            sid = b.add_icon(svc.id, svc.label, svc.shape_key, int_x, int_y)
            self._id_map[svc.id] = sid
            int_x += ICON_SLOT_W + 10

        # ── End-user icon (above on-prem or above tenant left edge) ──────
        user_svcs = [s for s in g.services if s.shape_key == "end_user"]
        usr_x = CANVAS_X
        usr_y = CANVAS_Y + 40
        for svc in user_svcs:
            sid = b.add_icon(svc.id, svc.label, svc.shape_key, usr_x, usr_y)
            self._id_map[svc.id] = sid
            usr_x += ICON_SLOT_W + 10

        # ── Lay out cloud regions: primary on row 1, DR/secondary on row 2 ─
        primary_regions = [r for r in cloud_regions if r.role == "primary"]
        secondary_regions = [r for r in cloud_regions if r.role != "primary"]

        ROW_GAP = 60  # vertical gap between primary and DR rows
        region_y_row1 = CANVAS_Y + 140
        region_layouts: list[tuple] = []

        # Row 1 — primary regions
        region_x = tenant_canvas_x + PAD
        max_row1_h = 0
        for region in primary_regions:
            rw, rh = sizer.region(region)
            region_layouts.append((region, region_x, region_y_row1, rw, rh))
            region_x += rw + REGION_GAP
            max_row1_h = max(max_row1_h, rh)
        max_row1_x = region_x

        # Row 2 — DR/secondary regions (below row 1)
        region_y_row2 = region_y_row1 + max_row1_h + ROW_GAP
        region_x2 = tenant_canvas_x + PAD
        max_row2_h = 0
        for region in secondary_regions:
            rw, rh = sizer.region(region)
            region_layouts.append((region, region_x2, region_y_row2, rw, rh))
            region_x2 += rw + REGION_GAP
            max_row2_h = max(max_row2_h, rh)
        max_row2_x = region_x2

        max_region_x = max(max_row1_x, max_row2_x)
        total_region_h = (max_row1_h + (ROW_GAP + max_row2_h if secondary_regions else 0))

        # ── Tenant wrapper sized to contain all region rows ───────────────
        tenant_w = (max_region_x - REGION_GAP) - tenant_canvas_x + PAD
        tenant_h = total_region_h + 140 + PAD * 2
        tenant_id = b.add_container(
            "tenant-root", g.title, "tenant",
            tenant_canvas_x, CANVAS_Y, tenant_w, tenant_h,
        )
        self._id_map["tenant-root"] = tenant_id

        # ── Place cloud regions ───────────────────────────────────────────
        for region, rx, ry, rw, rh in region_layouts:
            container_type = "region_dr" if region.role == "dr" else "region_primary"
            rid = b.add_container(region.id, region.label, container_type, rx, ry, rw, rh)
            self._id_map[region.id] = rid
            self._place_region_contents(region, rx, ry, rw, rh)

        # ── Orphan services (not placed anywhere) ─────────────────────────
        # place inside tenant bottom-right, not outside
        placed = set(self._id_map)
        orphan_svcs = [s for s in g.services if s.id not in placed]
        ox = tenant_canvas_x + PAD
        oy = CANVAS_Y + tenant_h - ICON_ROW_H - PAD
        for svc in orphan_svcs:
            sid = b.add_icon(svc.id, svc.label, svc.shape_key, ox, oy)
            self._id_map[svc.id] = sid
            ox += ICON_SLOT_W + 10

        # ── Connections ───────────────────────────────────────────────────
        # Connectivity diagrams only show gateway-layer flows.
        # Intra-VPC app egress (ANFW→NAT→IGW→Internet, WAF→ALB) creates long
        # diagonal lines that cross every container box they pass through.
        # Only draw edges where BOTH endpoints are network gateway services.
        CONNECTIVITY_GATEWAY_KEYS = {
            "transit_gateway", "direct_connect", "vpn_gateway",
            "waf", "route53", "internet_gateway",
            "internet_cloud", "end_user",
        }
        svc_shape = {s.id: s.shape_key for s in g.services}

        # Build service → cloud lookup by tracing container hierarchy
        region_cloud_map = {r.id: r.cloud for r in g.regions}
        ou_to_region_map = {o.id: o.region_id for o in g.ous}
        acct_to_ou_map = {a.id: a.ou_id for a in g.accounts}
        vpc_to_acct_map = {v.id: v.account_id for v in g.vpcs}

        def _svc_cloud(svc_id: str) -> str:
            svc = next((s for s in g.services if s.id == svc_id), None)
            if not svc:
                return ""
            cid = svc.container_id
            if cid in region_cloud_map:
                return region_cloud_map[cid]
            if cid in ou_to_region_map:
                return region_cloud_map.get(ou_to_region_map[cid], "")
            if cid in acct_to_ou_map:
                return region_cloud_map.get(ou_to_region_map.get(acct_to_ou_map[cid], ""), "")
            if cid in vpc_to_acct_map:
                acct_id = vpc_to_acct_map[cid]
                ou_id = acct_to_ou_map.get(acct_id, "")
                return region_cloud_map.get(ou_to_region_map.get(ou_id, ""), "")
            return ""

        # Build cell-id → (cx, cy) position map from placed cells
        cell_center: dict[str, tuple[float, float]] = {
            c.id: (c.x + c.w / 2, c.y + c.h / 2)
            for c in b._cells if not c.is_edge
        }
        # topology_id → center position
        svc_center: dict[str, tuple[float, float]] = {
            tid: cell_center[cid]
            for tid, cid in self._id_map.items()
            if cid in cell_center
        }

        # Waypoint y — route cross-cloud lines above the entire tenant box
        XCLOUD_WP_Y = CANVAS_Y - 60  # above the tenant top edge

        seen_conn_pairs: set[tuple[str, str]] = set()
        for conn in g.connections:
            src_shape = svc_shape.get(conn.source_id, "")
            tgt_shape = svc_shape.get(conn.target_id, "")
            if src_shape not in CONNECTIVITY_GATEWAY_KEYS or tgt_shape not in CONNECTIVITY_GATEWAY_KEYS:
                continue
            src = self._id_map.get(conn.source_id)
            tgt = self._id_map.get(conn.target_id)
            if not (src and tgt and src != tgt):
                continue
            # Deduplicate: treat A→B and B→A as the same visual edge
            pair = (min(src, tgt), max(src, tgt))
            if pair in seen_conn_pairs:
                continue
            seen_conn_pairs.add(pair)

            # Detect cross-cloud edges (AWS ↔ Azure) and inject above-boundary waypoints
            src_cloud = _svc_cloud(conn.source_id)
            tgt_cloud = _svc_cloud(conn.target_id)
            waypoints = []
            if src_cloud and tgt_cloud and src_cloud != tgt_cloud:
                src_cx = svc_center.get(conn.source_id, (0, 0))[0]
                tgt_cx = svc_center.get(conn.target_id, (0, 0))[0]
                # Two waypoints above tenant: arc up from source, across, then down to target
                waypoints = [(src_cx, XCLOUD_WP_Y), (tgt_cx, XCLOUD_WP_Y)]

            b.add_edge(conn.id, src, tgt, conn.edge_type, label=conn.label,
                       waypoints=waypoints)

        # ── Annotations ──────────────────────────────────────────────────
        ann_x = CANVAS_X
        ann_y = CANVAS_Y + tenant_h + 60
        for ann in g.annotations:
            if ann.step_number is not None:
                b.add_step_circle(f"{ann.id}-n", str(ann.step_number),
                                  ann_x, ann_y + 30, annotation_type=ann.annotation_type)
            b.add_annotation(ann.id, ann.text[:200], ann_x + 28, ann_y,
                             annotation_type=ann.annotation_type)
            ann_x += ANNOT_W + ANNOT_GAP
            if ann_x > CANVAS_X + 1600:
                ann_x = CANVAS_X
                ann_y += ANNOT_H + ANNOT_GAP

        return b

    # ── Region internals ─────────────────────────────────────────────────

    def _unplaced(self, svcs):
        """Filter to services not yet placed (avoids double-placement)."""
        return [s for s in svcs if s.id not in self._id_map]

    def _has_ou_content(self, ou_id: str) -> bool:
        """Return True if an OU has any services or accounts (skip empty OUs)."""
        g = self.g
        has_svcs = any(s.container_id == ou_id for s in g.services)
        has_accounts = any(a.ou_id == ou_id for a in g.accounts)
        return has_svcs or has_accounts

    def _has_account_content(self, account_id: str) -> bool:
        """Return True if an account has any services or VPCs (skip empty accounts)."""
        g = self.g
        has_svcs = any(s.container_id == account_id for s in g.services)
        has_vpcs = any(v.account_id == account_id for v in g.vpcs)
        return has_svcs or has_vpcs

    def _place_region_contents(self, region, rx: float, ry: float, rw: float, rh: float):
        b = self.builder
        g = self.g
        sizer = self.sizer

        # Skip empty OUs — Core/Governance/Foundation/Quarantine with no services or accounts
        ous = [o for o in g.ous if o.region_id == region.id and self._has_ou_content(o.id)]
        region_svcs = self._unplaced([s for s in g.services if s.container_id == region.id])

        content_y = ry + REGION_HDR + PAD

        # Region-level services ABOVE OUs
        if region_svcs:
            svc_x = rx + PAD
            for svc in region_svcs:
                sid = b.add_icon(svc.id, svc.label, svc.shape_key, svc_x, content_y)
                self._id_map[svc.id] = sid
                svc_x += ICON_SLOT_W + 10
            content_y += ICON_ROW_H + PAD

        # OUs below services
        ou_x = rx + PAD
        for ou in ous:
            ow, oh = sizer.ou(ou)
            oid = b.add_container(ou.id, ou.label, "ou", ou_x, content_y, ow, oh)
            self._id_map[ou.id] = oid
            self._place_ou_contents(ou, ou_x, content_y, ow, oh)
            ou_x += ow + OU_GAP

    def _place_ou_contents(self, ou, ox: float, oy: float, ow: float, oh: float):
        b = self.builder
        g = self.g
        sizer = self.sizer

        accounts = [a for a in g.accounts if a.ou_id == ou.id
                    and self._has_account_content(a.id)]
        ou_svcs = self._unplaced([s for s in g.services if s.container_id == ou.id])

        content_y = oy + OU_HDR + PAD

        # OU-level services ABOVE accounts
        if ou_svcs:
            svc_x = ox + PAD
            for svc in ou_svcs:
                sid = b.add_icon(svc.id, svc.label, svc.shape_key, svc_x, content_y)
                self._id_map[svc.id] = sid
                svc_x += ICON_SLOT_W + 10
            content_y += ICON_ROW_H + PAD

        # Accounts below services
        acct_x = ox + PAD
        for acct in accounts:
            aw, ah = sizer.account(acct)
            aid = b.add_container(acct.id, acct.label, "account", acct_x, content_y, aw, ah)
            self._id_map[acct.id] = aid
            self._place_account_contents(acct, acct_x, content_y, aw, ah)
            acct_x += aw + ACCT_GAP

    def _place_account_contents(self, acct, ax: float, ay: float, aw: float, ah: float):
        b = self.builder
        g = self.g
        sizer = self.sizer

        vpcs = [v for v in g.vpcs if v.account_id == acct.id]
        acct_svcs = self._unplaced([s for s in g.services if s.container_id == acct.id])

        content_y = ay + ACCT_HDR + PAD

        # Account-level services ABOVE VPCs
        if acct_svcs:
            svc_x = ax + PAD
            for svc in acct_svcs:
                sid = b.add_icon(svc.id, svc.label, svc.shape_key, svc_x, content_y)
                self._id_map[svc.id] = sid
                svc_x += ICON_SLOT_W + 10
            content_y += ICON_ROW_H + PAD

        # VPCs below services
        vpc_x = ax + PAD
        for vpc in vpcs:
            vw, vh = sizer.vpc(vpc)
            vid = b.add_container(vpc.id, vpc.label, "vpc", vpc_x, content_y, vw, vh)
            self._id_map[vpc.id] = vid
            self._place_vpc_contents(vpc, vpc_x, content_y, vw, vh)
            vpc_x += vw + VPC_GAP

    def _place_vpc_contents(self, vpc, vx: float, vy: float, vw: float, vh: float):
        b = self.builder
        g = self.g

        vpc_svcs = self._unplaced([s for s in g.services if s.container_id == vpc.id])

        # Subnet rows
        sub_y = vy + VPC_HDR + PAD
        for subnet in vpc.subnets:
            count_sfx = f" ×{subnet.count}" if subnet.count > 1 else ""
            sub_id = b.add_container(
                subnet.id, f"{subnet.label}{count_sfx}", "subnet",
                vx + PAD, sub_y,
                vw - PAD * 2, SUBNET_H,
            )
            self._id_map[subnet.id] = sub_id
            sub_y += SUBNET_H + SUBNET_GAP

        # Service icons
        svc_x = vx + PAD
        svc_y = sub_y + PAD
        for svc in vpc_svcs:
            sid = b.add_icon(svc.id, svc.label, svc.shape_key, svc_x, svc_y)
            self._id_map[svc.id] = sid
            svc_x += ICON_SLOT_W + 10


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _truncate(label: str, max_chars: int = 16) -> str:
    """Shorten long labels for diagram readability; preserve key acronyms."""
    ABBREVS = {
        "AWS Network Firewall": "ANFW",
        "Transit Gateway": "TGW",
        "Elastic Load Balancing": "ELB",
        "Internet Gateway": "IGW",
        "NAT Gateway": "NAT GW",
        "Direct Connect": "DX",
        "Identity and Access Management": "IAM",
        "IAM Identity Center": "SSO/IdC",
        "ExpressRoute Circuit": "ER Circuit",
        "Cisco SD-WAN Edge": "SD-WAN",
        "TGW Site-to-Site VPN": "TGW VPN",
        "Azure vWAN Hub VPN Gateway": "vWAN VPN GW",
        "Azure VNet Gateway": "VNet GW",
        "Route 53 Private DNS": "Route 53",
        "AWS WAF/Shield": "WAF/Shield",
    }
    for long, short in ABBREVS.items():
        if long.lower() in label.lower():
            return short
    if len(label) <= max_chars:
        return label
    # Split on common separators and take meaningful parts
    for sep in (" (", " - ", ": "):
        if sep in label:
            label = label.split(sep)[0]
    return label[:max_chars].rstrip()


def _short_uuid() -> str:
    return uuid.uuid4().hex[:20]


def _pretty_xml(raw: str) -> str:
    try:
        return minidom.parseString(raw).toprettyxml(indent="  ", encoding=None)  # type: ignore
    except Exception:
        return raw
