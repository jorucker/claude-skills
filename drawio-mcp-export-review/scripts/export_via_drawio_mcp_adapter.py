#!/usr/bin/env python3
"""Export a .drawio file to PNG using parsed geometry from the drawio MCP server module."""
import argparse
import importlib.util
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

DRAWIO_SERVER_PATH = Path("/Users/jorucker/code/CloudPlatformBuild-drawio-reader/mcp_servers/drawio_server.py")


def load_drawio_server(path: Path):
    spec = importlib.util.spec_from_file_location("drawio_server", str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def safe_font(size: int = 16):
    try:
        return ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def draw_arrow(draw: ImageDraw.ImageDraw, x1, y1, x2, y2, color=(31, 41, 55), width=3):
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    ah = 8
    draw.polygon([(x2, y2), (x2 - ah, y2 - ah // 2), (x2 - ah, y2 + ah // 2)], fill=color)


def main():
    parser = argparse.ArgumentParser(description="Export drawio to png via MCP parser adapter")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--page", type=int, default=0)
    parser.add_argument("--pad", type=int, default=40)
    args = parser.parse_args()

    drawio_path = Path(args.input)
    out_path = Path(args.output)

    if not drawio_path.exists():
        raise SystemExit(f"Input file not found: {drawio_path}")
    if not DRAWIO_SERVER_PATH.exists():
        raise SystemExit(f"drawio MCP server not found: {DRAWIO_SERVER_PATH}")

    server = load_drawio_server(DRAWIO_SERVER_PATH)
    pages = server._load_drawio(drawio_path)  # noqa: SLF001
    if not pages:
        raise SystemExit("No pages in drawio file")

    page = pages[min(max(args.page, 0), len(pages) - 1)]
    all_cells = page.get("_all_cells", {})

    vertices = []
    edges = []
    for cell in all_cells.values():
        if cell.get("is_vertex"):
            g = cell.get("geometry", {})
            if g.get("width", 0) > 0 and g.get("height", 0) > 0:
                vertices.append(cell)
        elif cell.get("is_edge"):
            edges.append(cell)

    if not vertices:
        raise SystemExit("No drawable vertex cells found")

    min_x = min(float(v["geometry"].get("x", 0)) for v in vertices)
    min_y = min(float(v["geometry"].get("y", 0)) for v in vertices)
    max_x = max(float(v["geometry"].get("x", 0)) + float(v["geometry"].get("width", 0)) for v in vertices)
    max_y = max(float(v["geometry"].get("y", 0)) + float(v["geometry"].get("height", 0)) for v in vertices)

    pad = args.pad
    w = int(max_x - min_x + pad * 2)
    h = int(max_y - min_y + pad * 2 + 80)

    img = Image.new("RGB", (max(w, 1200), max(h, 400)), (248, 251, 255))
    draw = ImageDraw.Draw(img)

    title_font = safe_font(28)
    node_font = safe_font(14)
    sub_font = safe_font(12)

    title = "Impact Analyzer Reference Architecture"
    draw.text((pad, 16), title, fill=(15, 23, 42), font=title_font)

    id_to_rect = {}

    # Draw nodes first
    for v in vertices:
        g = v["geometry"]
        x = int(float(g.get("x", 0)) - min_x + pad)
        y = int(float(g.get("y", 0)) - min_y + pad + 50)
        vw = int(float(g.get("width", 0)))
        vh = int(float(g.get("height", 0)))

        draw.rounded_rectangle((x, y, x + vw, y + vh), radius=12, fill=(218, 232, 252), outline=(108, 142, 191), width=2)

        raw = str(v.get("raw_label", ""))
        lines = [ln.strip() for ln in raw.split("\\n") if ln.strip()]
        if not lines:
            lines = [v.get("id", "component")]

        draw.text((x + 10, y + 10), lines[0], fill=(15, 23, 42), font=node_font)
        if len(lines) > 1:
            draw.text((x + 10, y + 34), lines[1][:48], fill=(51, 65, 85), font=sub_font)
        if len(lines) > 2:
            draw.text((x + 10, y + vh - 20), lines[2][:40], fill=(51, 65, 85), font=sub_font)

        id_to_rect[v.get("id")] = (x, y, x + vw, y + vh)

    # Draw edges on top
    for e in edges:
        s = e.get("source")
        t = e.get("target")
        if s not in id_to_rect or t not in id_to_rect:
            continue
        sx1, sy1, sx2, sy2 = id_to_rect[s]
        tx1, ty1, tx2, ty2 = id_to_rect[t]
        x1 = sx2
        y1 = (sy1 + sy2) // 2
        x2 = tx1
        y2 = (ty1 + ty2) // 2
        draw_arrow(draw, x1, y1, x2, y2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    print(f"PNG exported: {out_path}")


if __name__ == "__main__":
    main()
