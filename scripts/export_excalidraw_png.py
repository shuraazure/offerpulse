"""Render `.excalidraw` v2 JSON files to crisp 2x PNG images via headless Chrome.

Preserves exact coordinates, colors, stroke styles, rounded shapes, diamonds, ellipses,
arrows with arrowheads, text alignment, and ALL embedded base64 SVG brand icon images!
"""

from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ROOT = Path(__file__).resolve().parent.parent
OUT_PNG_DIR = ROOT / "docs" / "arch" / "png"


def _dash(style: str) -> str:
    if style == "dashed":
        return 'stroke-dasharray="9 6"'
    if style == "dotted":
        return 'stroke-dasharray="2 5"'
    return ""


def _render_element(el: dict, files: dict[str, dict]) -> str:
    t = el["type"]
    x, y, w, h = el["x"], el["y"], el["width"], el["height"]
    stroke = el.get("strokeColor", "#1C1C1C")
    fill = el.get("backgroundColor", "transparent")
    sw = el.get("strokeWidth", 2)
    dash = _dash(el.get("strokeStyle", "solid"))
    op = el.get("opacity", 100) / 100.0
    op_attr = f'opacity="{op}"' if op < 1 else ""

    if t == "rectangle":
        rx = 0 if el.get("roundness") is None else min(12, min(w, h) * 0.14)
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {dash} {op_attr}/>'
        )
    if t == "ellipse":
        return (
            f'<ellipse cx="{x + w/2}" cy="{y + h/2}" rx="{w/2}" ry="{h/2}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {dash} {op_attr}/>'
        )
    if t == "diamond":
        pts = f"{x + w/2},{y} {x + w},{y + h/2} {x + w/2},{y + h} {x},{y + h/2}"
        return (
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linejoin="round" {dash} {op_attr}/>'
        )
    if t == "image":
        f = files.get(el.get("fileId", ""))
        if not f:
            return ""
        href = f["dataURL"]
        return f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{href}" preserveAspectRatio="xMidYMid meet"/>'
    if t in ("line", "arrow"):
        pts = el.get("points", [])
        if len(pts) < 2:
            return ""
        abs_pts = [(x + px, y + py) for px, py in pts]
        d_str = " ".join(
            [f"M {abs_pts[0][0]:.1f} {abs_pts[0][1]:.1f}"]
            + [f"L {px:.1f} {py:.1f}" for px, py in abs_pts[1:]]
        )
        marker = f'marker-end="url(#arrow_{stroke.replace("#", "")})"' if t == "arrow" and el.get("endArrowhead") else ""
        return (
            f'<path d="{d_str}" fill="none" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" {dash} {marker}/>'
        )
    if t == "text":
        text_val = el.get("text", "")
        fs = el.get("fontSize", 14)
        align = el.get("textAlign", "left")
        lh = fs * el.get("lineHeight", 1.24)
        lines = text_val.split("\n")
        anchor = "middle" if align == "center" else ("end" if align == "right" else "start")
        tx = x + w / 2 if align == "center" else (x + w if align == "right" else x)
        ty_start = y + fs * 0.92
        font_stack = "'Virgil', 'Architects Daughter', 'Patrick Hand', 'Segoe Print', 'Comic Sans MS', cursive, sans-serif"
        weight = "700" if fs >= 17 else ("600" if fs >= 13 else "500")
        tspans = "".join(
            f'<tspan x="{tx:.1f}" y="{ty_start + i * lh:.1f}">{html.escape(ln)}</tspan>'
            for i, ln in enumerate(lines)
        )
        return (
            f'<text font-family="{font_stack}" font-size="{fs}" font-weight="{weight}" '
            f'fill="{stroke}" text-anchor="{anchor}">{tspans}</text>'
        )
    return ""


def export_one(excal_path: Path, png_path: Path) -> None:
    doc = json.loads(excal_path.read_text(encoding="utf-8"))
    els = [e for e in doc["elements"] if not e.get("isDeleted")]
    files = doc.get("files", {})
    bg = doc.get("appState", {}).get("viewBackgroundColor", "#FAF9F5")

    # Compute tight canvas bounds with generous padding
    xs, ys = [], []
    for e in els:
        if e["type"] in ("line", "arrow"):
            for px, py in e.get("points", []):
                xs.append(e["x"] + px)
                ys.append(e["y"] + py)
        else:
            xs.extend([e["x"], e["x"] + e["width"]])
            ys.extend([e["y"], e["y"] + e["height"]])
    pad = 28
    min_x, max_x = min(xs) - pad, max(xs) + pad
    min_y, max_y = min(ys) - pad, max(ys) + pad
    vw, vh = int(max_x - min_x) + 1, int(max_y - min_y) + 1

    # Unique arrowhead markers per stroke color
    arrow_colors = {e.get("strokeColor", "#1C1C1C") for e in els if e["type"] == "arrow"}
    defs = "".join(
        f'<marker id="arrow_{c.replace("#", "")}" viewBox="0 0 10 10" refX="8.5" refY="5" '
        f'markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
        f'<path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{c}"/></marker>'
        for c in sorted(arrow_colors)
    )

    body_svg = "\n".join(_render_element(e, files) for e in els)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw}" height="{vh}" '
        f'viewBox="{min_x:.1f} {min_y:.1f} {vw} {vh}">'
        f"<defs>{defs}</defs>"
        f'<rect x="{min_x:.1f}" y="{min_y:.1f}" width="{vw}" height="{vh}" fill="{bg}"/>'
        # Subtle Excalidraw dot grid
        f"{body_svg}</svg>"
    )

    html_doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Architects+Daughter&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet" />
<style>
  html, body {{ margin: 0; padding: 0; background: {bg}; overflow: hidden; }}
  svg {{ display: block; width: {vw}px; height: {vh}px; }}
</style>
</head>
<body>{svg}</body>
</html>"""

    png_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_html = png_path.with_suffix(".tmp.html")
    tmp_html.write_text(html_doc, encoding="utf-8")
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--window-size={vw},{vh}",
        "--force-device-scale-factor=2",
        f"--screenshot={png_path}",
        tmp_html.as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    tmp_html.unlink(missing_ok=True)
    print(f"PNG OK: {png_path.name:40s} | {vw*2}x{vh*2}px | {png_path.stat().st_size/1024:.1f} KB")


def main() -> None:
    targets = [
        (ROOT / "OfferPulse_Architecture.excalidraw", OUT_PNG_DIR / "OfferPulse_Architecture.png"),
        (ROOT / "docs/arch/01_Ingestion_Contract_DLQ.excalidraw", OUT_PNG_DIR / "01_Ingestion_Contract_DLQ.png"),
        (ROOT / "docs/arch/02_Silver_Dedup_LateRTO_SCD2.excalidraw", OUT_PNG_DIR / "02_Silver_Dedup_LateRTO_SCD2.png"),
        (ROOT / "docs/arch/03_Gold_Margin_Timing_Bandit.excalidraw", OUT_PNG_DIR / "03_Gold_Margin_Timing_Bandit.png"),
        (ROOT / "docs/arch/04_Orchestration_CI_ScaleUp.excalidraw", OUT_PNG_DIR / "04_Orchestration_CI_ScaleUp.png"),
    ]
    for src, dst in targets:
        export_one(src, dst)


if __name__ == "__main__":
    main()
