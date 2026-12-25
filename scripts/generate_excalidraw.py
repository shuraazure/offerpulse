"""Generate a vibrant, icon-rich Excalidraw v2 Master Architecture Diagram for OfferPulse v1.3.

Open directly on https://excalidraw.com (Menu -> Open). All 27 SVG icons are embedded as
base64 data URIs inside `files` so the file works 100% self-contained.
"""

from __future__ import annotations

import base64
import json
import random
import re
import time
from pathlib import Path

ICONS_DIR = Path(__file__).resolve().parent / "icons"
RNG = random.Random(2026)
NOW_MS = int(time.time() * 1000)

ELEMENTS: list[dict] = []
FILES: dict[str, dict] = {}
_COUNTER = 0


def _nid(prefix: str = "el") -> str:
    global _COUNTER
    _COUNTER += 1
    return f"{prefix}_{_COUNTER:04d}"


def _wrap_badge(inner_svg: str, bg: str = "#FFFFFF", border: str = "#1C1C1C", rx: int = 14) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
        f'<rect x="2" y="2" width="60" height="60" rx="{rx}" fill="{bg}" stroke="{border}" stroke-width="3"/>'
        f"{inner_svg}"
        f"</svg>"
    )


def _embed_simple_icon(name: str, bg: str = "#FFFFFF", border: str = "#1C1C1C") -> str:
    raw = (ICONS_DIR / f"{name}.svg").read_text(encoding="utf-8")
    m = re.search(r"<svg[^>]*>(.*)</svg>", raw, flags=re.S)
    inner = m.group(1) if m else raw
    fill_m = re.search(r'<svg[^>]*fill="([^"]+)"', raw)
    fill_attr = f' fill="{fill_m.group(1)}"' if fill_m else ""
    wrapped_inner = f'<g transform="translate(13, 13) scale(1.583)"{fill_attr}>{inner}</g>'
    return _wrap_badge(wrapped_inner, bg=bg, border=border)


BESPOKE_SVGS: dict[str, str] = {
    "dbt": _wrap_badge(
        '<g transform="translate(10, 10) scale(0.69)">'
        '<path d="M51 9c-4-4-11-4-15 0l-4 4-4-4C24 5 17 5 13 9 9 13 9 20 13 24l4 4-4 4c-4 4-4 11 0 15 4 4 11 4 15 0l4-4 4 4c4 4 11 4 15 0 4-4 4-11 0-15l-4-4 4-4c4-4 4-11 0-15zM32 39l-7-7 7-7 7 7-7 7z" fill="#FF694B"/>'
        '<rect x="27" y="27" width="10" height="10" transform="rotate(45 32 32)" fill="#FFFFFF"/>'
        "</g>",
        bg="#FFF5F2",
    ),
    "adf": _wrap_badge(
        '<g transform="translate(10,12)">'
        '<path d="M4 34V18l12 8V18l12 8V8h12v26H4z" fill="#0078D4" stroke="#004578" stroke-width="2" stroke-linejoin="round"/>'
        '<rect x="30" y="13" width="6" height="6" rx="1" fill="#50E6FF"/>'
        '<rect x="30" y="23" width="6" height="6" rx="1" fill="#FFFFFF"/>'
        '<rect x="10" y="28" width="5" height="6" fill="#50E6FF"/>'
        '<rect x="20" y="28" width="5" height="6" fill="#50E6FF"/>'
        "</g>",
        bg="#EEF7FF",
    ),
    "delta": _wrap_badge(
        '<path d="M32 12L51 47H13L32 12z" fill="#00ADD4" stroke="#1C1C1C" stroke-width="2.5" stroke-linejoin="round"/>'
        '<path d="M32 23L42 42H22L32 23z" fill="#FFFFFF"/>',
        bg="#E6FAFF",
    ),
    "bag": _wrap_badge(
        '<path d="M19 24h26l3 26H16l3-26z" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.8" stroke-linejoin="round"/>'
        '<path d="M24 24v-4a8 8 0 0 1 16 0v4" fill="none" stroke="#1C1C1C" stroke-width="2.8" stroke-linecap="round"/>'
        '<circle cx="26" cy="34" r="2.2" fill="#1C1C1C"/><circle cx="38" cy="34" r="2.2" fill="#1C1C1C"/>',
        bg="#FFFFFF",
    ),
    "users": _wrap_badge(
        '<circle cx="25" cy="24" r="7" fill="#B9C2DE" stroke="#1C1C1C" stroke-width="2.4"/>'
        '<path d="M13 46c0-7 5-12 12-12s12 5 12 12" fill="#B9C2DE" stroke="#1C1C1C" stroke-width="2.4" stroke-linejoin="round"/>'
        '<circle cx="42" cy="26" r="5.5" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.2"/>'
        '<path d="M36 46c1-5.5 4.5-9 9.5-9 3.5 0 6 2 7 6" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.2" stroke-linecap="round"/>',
        bg="#FFFFFF",
    ),
    "truck": _wrap_badge(
        '<rect x="10" y="20" width="27" height="20" rx="3" fill="#FFD8A8" stroke="#1C1C1C" stroke-width="2.4"/>'
        '<path d="M37 26h10l7 8v6H37V26z" fill="#FF922B" stroke="#1C1C1C" stroke-width="2.4" stroke-linejoin="round"/>'
        '<circle cx="21" cy="42" r="5" fill="#1C1C1C"/><circle cx="21" cy="42" r="2" fill="#FFFFFF"/>'
        '<circle cx="45" cy="42" r="5" fill="#1C1C1C"/><circle cx="45" cy="42" r="2" fill="#FFFFFF"/>',
        bg="#FFF9F0",
    ),
    "shield_x": _wrap_badge(
        '<path d="M32 10L50 17v14c0 12-8 19-18 23-10-4-18-11-18-23V17l18-7z" fill="#FF6B6B" stroke="#7F1D1D" stroke-width="2.6" stroke-linejoin="round"/>'
        '<path d="M25 25l14 14M39 25L25 39" stroke="#FFFFFF" stroke-width="3.6" stroke-linecap="round"/>',
        bg="#FFF0F0", border="#C92A2A",
    ),
    "shield_ok": _wrap_badge(
        '<path d="M32 10L50 17v14c0 12-8 19-18 23-10-4-18-11-18-23V17l18-7z" fill="#40C057" stroke="#1C1C1C" stroke-width="2.5" stroke-linejoin="round"/>'
        '<path d="M23 32l6 6 12-13" fill="none" stroke="#FFFFFF" stroke-width="3.8" stroke-linecap="round" stroke-linejoin="round"/>',
        bg="#EBFBEE",
    ),
    "scd2": _wrap_badge(
        '<path d="M16 32a16 16 0 1 1 5 11.7" fill="none" stroke="#1C1C1C" stroke-width="3.2" stroke-linecap="round"/>'
        '<path d="M12 24l4 8 8-4" fill="none" stroke="#1C1C1C" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M32 22v11l7 4" fill="none" stroke="#2D6A4F" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>',
        bg="#EBFC68",
    ),
    "timer": _wrap_badge(
        '<rect x="26" y="10" width="12" height="5" rx="2" fill="#1C1C1C"/>'
        '<circle cx="32" cy="35" r="17" fill="#B9C2DE" stroke="#1C1C1C" stroke-width="2.8"/>'
        '<circle cx="32" cy="35" r="12" fill="#FFFFFF"/>'
        '<path d="M32 27v8l6 4" fill="none" stroke="#E85D4A" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
        bg="#FFFFFF",
    ),
    "star": _wrap_badge(
        '<polygon points="32,12 37.9,24 51,25.9 41.5,35.2 43.7,48.2 32,42 20.3,48.2 22.5,35.2 13,25.9 26.1,24" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.4" stroke-linejoin="round"/>',
        bg="#1C1C1C", border="#EBFC68",
    ),
    "target": _wrap_badge(
        '<circle cx="32" cy="32" r="19" fill="#FFFFFF" stroke="#1C1C1C" stroke-width="2.6"/>'
        '<circle cx="32" cy="32" r="12" fill="#E85D4A" stroke="#1C1C1C" stroke-width="2"/>'
        '<circle cx="32" cy="32" r="5" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2"/>',
        bg="#FFFFFF",
    ),
    "rupee": _wrap_badge(
        '<circle cx="32" cy="32" r="20" fill="#D3F9D8" stroke="#2D6A4F" stroke-width="2.6"/>'
        '<text x="32" y="42" text-anchor="middle" font-family="Arial, sans-serif" font-size="30" font-weight="700" fill="#1C1C1C">₹</text>',
        bg="#FFFFFF",
    ),
    "table": _wrap_badge(
        '<ellipse cx="32" cy="18" rx="16" ry="6" fill="#B9C2DE" stroke="#1C1C1C" stroke-width="2.4"/>'
        '<path d="M16 18v26c0 3.3 7.2 6 16 6s16-2.7 16-6V18" fill="#E7F5FF" stroke="#1C1C1C" stroke-width="2.4"/>'
        '<path d="M16 27c0 3.3 7.2 6 16 6s16-2.7 16-6" fill="none" stroke="#1C1C1C" stroke-width="2.2"/>'
        '<path d="M16 36c0 3.3 7.2 6 16 6s16-2.7 16-6" fill="none" stroke="#1C1C1C" stroke-width="2.2"/>',
        bg="#FFFFFF",
    ),
    "tag": _wrap_badge(
        '<path d="M14 34l18-18h14v14L28 48 14 34z" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.6" stroke-linejoin="round"/>'
        '<circle cx="40" cy="22" r="3" fill="#1C1C1C"/>',
        bg="#FFFFFF",
    ),
    "warn": _wrap_badge(
        '<path d="M32 12L52 48H12L32 12z" fill="#EBFC68" stroke="#1C1C1C" stroke-width="2.6" stroke-linejoin="round"/>'
        '<line x1="32" y1="24" x2="32" y2="36" stroke="#1C1C1C" stroke-width="3.6" stroke-linecap="round"/>'
        '<circle cx="32" cy="42" r="2.4" fill="#1C1C1C"/>',
        bg="#FFF9DB", border="#E67700",
    ),
}


def register_icon(key: str) -> str:
    fid = f"icon_{key}"
    if fid in FILES:
        return fid
    if key in BESPOKE_SVGS:
        svg = BESPOKE_SVGS[key]
    else:
        bg_map = {
            "databricks": "#FFF0ED",
            "apacheairflow": "#E8F4FF",
            "apachespark": "#FFF1E8",
            "duckdb": "#FFF9DB",
            "python": "#EEF5FF",
            "pydantic": "#FFF0F6",
            "fastapi": "#E6FCF5",
            "react": "#E6F9FF",
            "tailwindcss": "#E3FAFC",
            "githubactions": "#EDF5FF",
            "docker": "#E7F5FF",
            "render": "#F1EFE6",
            "github": "#F1F3F5",
        }
        svg = _embed_simple_icon(key, bg=bg_map.get(key, "#FFFFFF"))
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    FILES[fid] = {
        "mimeType": "image/svg+xml",
        "id": fid,
        "dataURL": f"data:image/svg+xml;base64,{b64}",
        "created": NOW_MS,
        "lastRetrieved": NOW_MS,
    }
    return fid


def _base(el_type: str, x: float, y: float, w: float, h: float, **extra) -> dict:
    obj = {
        "id": extra.pop("id", _nid(el_type)),
        "type": el_type,
        "x": round(x, 1),
        "y": round(y, 1),
        "width": round(w, 1),
        "height": round(h, 1),
        "angle": 0,
        "strokeColor": "#1C1C1C",
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": {"type": 3},
        "seed": RNG.randint(1, 2_000_000_000),
        "version": 1,
        "versionNonce": RNG.randint(1, 2_000_000_000),
        "isDeleted": False,
        "boundElements": [],
        "updated": NOW_MS,
        "link": None,
        "locked": False,
    }
    obj.update(extra)
    return obj


def add_rect(
    x: float, y: float, w: float, h: float,
    fill: str = "#FFFFFF", stroke: str = "#1C1C1C",
    stroke_style: str = "solid", stroke_width: int = 2,
    roundness: int = 3, roughness: int = 1, opacity: int = 100,
) -> dict:
    el = _base(
        "rectangle", x, y, w, h,
        backgroundColor=fill, strokeColor=stroke,
        strokeStyle=stroke_style, strokeWidth=stroke_width,
        roundness={"type": roundness} if roundness else None,
        roughness=roughness, opacity=opacity,
    )
    ELEMENTS.append(el)
    return el


def add_ellipse(x: float, y: float, w: float, h: float, fill: str = "#1C1C1C", stroke: str = "#1C1C1C") -> dict:
    el = _base("ellipse", x, y, w, h, backgroundColor=fill, strokeColor=stroke, strokeWidth=2)
    ELEMENTS.append(el)
    return el


def add_text(
    x: float, y: float, text: str,
    font_size: int = 15, color: str = "#1C1C1C",
    center: bool = False, max_w: float | None = None, font_family: int = 1,
) -> dict:
    lines = text.split("\n")
    est_w = max_w or max(len(ln) for ln in lines) * font_size * 0.56
    est_h = len(lines) * font_size * 1.28
    tx = (x - est_w / 2) if center else x
    ty = (y - est_h / 2) if center else y
    el = _base(
        "text", tx, ty, est_w, est_h,
        strokeColor=color, roundness=None,
        text=text, originalText=text, fontSize=font_size,
        fontFamily=font_family,
        textAlign="center" if center else "left",
        verticalAlign="middle" if center else "top",
        baseline=int(font_size * 0.85),
        containerId=None, lineHeight=1.24, autoResize=True,
    )
    ELEMENTS.append(el)
    return el


def add_icon(key: str, x: float, y: float, size: float = 38) -> None:
    fid = register_icon(key)
    ELEMENTS.append(
        _base(
            "image", x, y, size, size,
            strokeColor="transparent", backgroundColor="transparent",
            roundness=None, roughness=0,
            fileId=fid, status="saved", scale=[1, 1],
        )
    )


def add_zone(
    num: str, title: str, x: float, y: float, w: float, h: float,
    fill: str, shadow_fill: str = "#1C1C1C", header_icon: str | None = None,
) -> None:
    add_rect(x + 7, y + 7, w, h, fill=shadow_fill, stroke=shadow_fill, stroke_width=2, roughness=0)
    add_rect(x, y, w, h, fill=fill, stroke="#1C1C1C", stroke_width=2)
    add_ellipse(x + 14, y + 12, 32, 32, fill="#1C1C1C", stroke="#1C1C1C")
    add_text(x + 30, y + 28, num, font_size=14, color="#EBFC68", center=True, max_w=28)
    add_text(x + 56, y + 18, title, font_size=17, color="#1C1C1C", max_w=w - 96)
    if header_icon:
        add_icon(header_icon, x + w - 46, y + 10, size=34)


def add_icon_card(
    x: float, y: float, w: float, h: float,
    title: str, subtitle: str, icon: str,
    fill: str = "#FFFFFF", stroke: str = "#1C1C1C",
    stroke_style: str = "solid", title_color: str = "#1C1C1C",
    sub_color: str = "#495057", extra_icon: str | None = None,
    shadow: bool = True, title_size: int = 13, sub_size: int = 10,
) -> None:
    if shadow:
        add_rect(x + 3, y + 3, w, h, fill="#1C1C1C", stroke="#1C1C1C", stroke_width=1, roughness=0)
    add_rect(x, y, w, h, fill=fill, stroke=stroke, stroke_style=stroke_style, stroke_width=2)
    icon_sz = 36 if h >= 72 else 30
    add_icon(icon, x + 10, y + (h - icon_sz) / 2, size=icon_sz)
    if extra_icon:
        add_icon(extra_icon, x + w - 34, y + 7, size=26)
    text_x = x + 10 + icon_sz + 10
    text_w = w - (10 + icon_sz + 14) - (28 if extra_icon else 0)
    if subtitle:
        extra_drop = 8 if "\n" in title else 0
        add_text(text_x, y + h * 0.20 - 4, title, font_size=title_size, color=title_color, max_w=text_w)
        add_text(text_x, y + h * 0.46 + extra_drop, subtitle, font_size=sub_size, color=sub_color, max_w=text_w)
    else:
        add_text(text_x, y + h / 2 - title_size * 0.65, title, font_size=title_size, color=title_color, max_w=text_w)


def add_diamond(x: float, y: float, w: float, h: float, label: str, fill: str = "#EBFC68", font_size: int = 11) -> None:
    el = _base("diamond", x, y, w, h, backgroundColor=fill, strokeColor="#1C1C1C", strokeWidth=2, roundness={"type": 2})
    ELEMENTS.append(el)
    add_text(x + w / 2, y + h / 2, label, font_size=font_size, center=True, max_w=w * 0.68)


def add_pill(x: float, y: float, w: float, h: float, text: str, fill: str = "#EBFC68", color: str = "#1C1C1C", font_size: int = 10) -> None:
    add_rect(x, y, w, h, fill=fill, stroke="#1C1C1C", stroke_width=1.5, roundness=3, roughness=1)
    add_text(x + w / 2, y + h / 2, text, font_size=font_size, color=color, center=True, max_w=w - 6)


def add_arrow(
    pts: list[tuple[float, float]],
    color: str = "#1C1C1C", dashed: bool = False, width: int = 2,
    label: str | None = None, label_pos: tuple[float, float] | None = None,
    label_fill: str = "#FFFFFF",
) -> None:
    x0, y0 = pts[0]
    rel = [[round(px - x0, 1), round(py - y0, 1)] for px, py in pts]
    xs = [p[0] for p in rel]
    ys = [p[1] for p in rel]
    ELEMENTS.append(
        _base(
            "arrow", x0, y0, max(xs) - min(xs) or 1, max(ys) - min(ys) or 1,
            strokeColor=color, strokeWidth=width,
            strokeStyle="dashed" if dashed else "solid",
            roundness={"type": 2}, points=rel,
            lastCommittedPoint=None, startBinding=None, endBinding=None,
            startArrowhead=None, endArrowhead="arrow",
        )
    )
    if label and label_pos:
        lw = max(48, len(label) * 6.8 + 12)
        add_rect(label_pos[0] - lw / 2, label_pos[1] - 10, lw, 20, fill=label_fill, stroke=color, stroke_width=1.5, roughness=0)
        add_text(label_pos[0], label_pos[1], label, font_size=10, color=color, center=True, max_w=lw - 4)


def build_diagram() -> dict:
    # Header banner
    add_rect(40, 22, 1660, 92, fill="#EBFC68", stroke="#1C1C1C", stroke_width=2, roundness=0, roughness=0)
    add_rect(32, 14, 1660, 92, fill="#FFFFFF", stroke="#1C1C1C", stroke_width=2, roundness=0, roughness=1)
    add_icon("star", 50, 32, size=56)
    add_text(120, 28, "OfferPulse v1.3  —  Marketing Data Architecture", font_size=30, max_w=920)
    add_text(
        120, 68,
        "18 dbt Models · 36/36 Tests · P&L-Safe DLQ Split · 18% GST & HSN 5% · Incremental ingested_at Merge · 2-Stage Bandit",
        font_size=12, color="#495057", max_w=960,
    )
    header_logos = ["adf", "databricks", "delta", "apachespark", "duckdb", "dbt", "apacheairflow", "fastapi", "react", "tailwindcss", "docker", "githubactions"]
    lx = 1142
    for key in header_logos:
        add_icon(key, lx, 38, size=40)
        lx += 44

    # ZONE 01: Sources
    add_zone("01", "Sources", 32, 142, 276, 512, fill="#FFE8CC", shadow_fill="#E8590C", header_icon="bag")
    add_icon_card(50, 198, 240, 90, "Storefront Lab (Live)", "Real hover dwell_ms\ntoggles · cart · buy", icon="bag", extra_icon="timer")
    add_icon_card(50, 306, 240, 90, "Traffic Simulator", "4 segments · 85% mobile\n1,804 sessions · chaos", icon="users", extra_icon="python")
    add_icon_card(50, 414, 240, 90, "Courier RTO Webhook", "Late arrival +36–120h\nCOD & Prepaid RTO", icon="truck")
    add_icon_card(50, 522, 240, 102, "ADF Templates*", "Lookup → ForEach Copy\ninfra/adf/ · Azure-ready", icon="adf", fill="#FFF4E6", stroke_style="dashed", shadow=False)

    # ZONE 02: Bronze & Contract Gate (DLQ vs Policy Flag split!)
    add_zone("02", "Bronze Lake", 358, 142, 302, 512, fill="#F1F3F5", shadow_fill="#495057", header_icon="delta")
    add_diamond(414, 200, 190, 122, "Contract Gate\nv1.2 · Offer Cap", fill="#EBFC68", font_size=11)
    add_icon("pydantic", 374, 200, size=34)
    add_icon("apachespark", 604, 200, size=34)

    add_icon_card(
        378, 358, 262, 124,
        "bronze.events (Delta)",
        "Valid + Policy-Flagged orders\nB2G1 cap 33.4% · others 30%\n4 stacked flagged (in P&L!)",
        icon="delta", extra_icon="warn", sub_size=10,
    )
    add_icon_card(
        378, 504, 262, 122,
        "bronze.dlq (Tech ONLY)",
        "55 rows: SCHEMA_DRIFT\nINVALID_AMOUNT · BAD_TS\nBOT_SPEED (<50ms dwell)\nnon-purchase UNKNOWN_SKU",
        icon="shield_x", fill="#FFE3E3", stroke="#C92A2A",
        title_color="#7F1D1D", sub_color="#7F1D1D", sub_size=9,
    )

    # ZONE 03: Silver Layer (native delta-rs MERGE)
    add_zone("03", "Silver Layer", 710, 142, 274, 512, fill="#D3F9D8", shadow_fill="#2D6A4F", header_icon="databricks")
    add_icon_card(
        730, 204, 234, 108,
        "silver.events",
        "Native DeltaTable.merge()\non event_id (no RAM scan)\nPySpark & delta-rs parity",
        icon="delta", extra_icon="apachespark", sub_size=10,
    )
    add_icon_card(
        730, 340, 234, 114,
        "raw_orders &\nraw_rto_updates",
        "explode() SKU COGS\ningested_at watermark\nlatest RTO wins",
        icon="table", extra_icon="truck", sub_size=10,
    )
    add_icon_card(
        730, 482, 234, 106,
        "raw_products (+inferred)\n& raw_offers",
        "gst_rate: 5% / 18% (GST 2.0)\nmax_allowed_discount_pct",
        icon="tag", extra_icon="scd2", title_size=11, sub_size=9,
    )
    add_pill(748, 608, 198, 24, "Zero-drop Finance P&L!", fill="#FFFFFF", color="#2D6A4F", font_size=10)

    # ZONE 04: Dual-Target dbt (18 models, 1 snapshot, 36 tests)
    add_zone("04", "dbt (18m · 36t)", 1034, 142, 348, 512, fill="#FAF9F5", shadow_fill="#FF694B", header_icon="dbt")
    add_pill(1054, 192, 166, 26, "cross_db: arg_max/max_by", fill="#F7D6E0", font_size=9)
    add_icon("duckdb", 1296, 189, size=32)
    add_icon("databricks", 1334, 189, size=32)

    add_icon_card(
        1052, 232, 150, 86,
        "dim_offer_scd2\n→ _clean view", "check strategy\n1970-01-01 clamp",
        icon="scd2", fill="#EBFC68", title_size=11, sub_size=9,
    )
    add_icon_card(
        1214, 232, 150, 86,
        "int_sessions", "30m · dwell p50/90\ncontext_bucket",
        icon="timer", fill="#FFFFFF", title_size=12, sub_size=9,
    )
    add_diamond(1134, 336, 148, 78, "Cart-Lock PIT\nsession_start_ts", fill="#B9C2DE", font_size=10)
    add_icon_card(
        1052, 428, 312, 82,
        "fct_orders_net_margin (INCR MERGE)",
        "7d lookback + ingested_at RTO · 18% GST\nCOD -₹206 · Prepaid -(₹174 + 2% PG)",
        icon="rupee", title_size=11, sub_size=9,
    )
    add_icon_card(
        1052, 524, 152, 82,
        "mart_ops_\nanomalies", "4 stacked orders\nin P&L, alert Ops",
        icon="warn", fill="#FFF9DB", title_size=11, sub_size=9,
    )
    add_icon_card(
        1212, 524, 152, 82,
        "mart_bandit_\ntraining_set", "881 / 178 cohort\n≥120h & clean",
        icon="shield_ok", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", title_size=10, sub_size=9,
    )
    add_icon("shield_ok", 1072, 616, size=28)
    add_text(1108, 621, "36/36 dbt tests PASS (full + incr)", font_size=11, color="#2D6A4F", max_w=260)

    # ZONE 05: Two-Stage Contextual Bandit & Live OS
    add_zone("05", "Bandit & OS", 1432, 142, 260, 512, fill="#C5CCE8", shadow_fill="#1C1C1C", header_icon="react")
    add_icon_card(
        1450, 206, 224, 122,
        "2-Stage Bandit",
        "Beta-Binomial CVR ×\nCond. Normal ₹ Margin\nContextual + Oracle\n10% Holdout Floor",
        icon="target", fill="#EBFC68", title_size=13, sub_size=9,
    )
    add_icon_card(
        1450, 352, 224, 88,
        "FastAPI + DuckDB", "REST + live ingest\nreconciliation API",
        icon="fastapi", extra_icon="duckdb", title_size=13, sub_size=10,
    )
    add_icon_card(
        1450, 464, 224, 162,
        "React 18 UI (6 Tabs)",
        "Elasticity OS (Ctx/Oracle)\nStorefront Lab (stopwatch)\nTiming Lab (p50/p90)\nMargin & RTO (18% GST)\nDLQ & Ops Anomalies\ndbt Lineage & Code",
        icon="react", extra_icon="tailwindcss", fill="#1C1C1C",
        title_color="#EBFC68", sub_color="#FAF9F5", title_size=12, sub_size=9,
    )

    # BOTTOM SWIMLANE
    add_rect(32, 692, 1660, 126, fill="#F1EFE6", stroke="#1C1C1C", stroke_width=2, stroke_style="dashed")
    add_pill(50, 678, 300, 26, "Orchestration · Cloud Parity · CI/CD", fill="#1C1C1C", color="#EBFC68", font_size=11)
    add_icon_card(52, 718, 514, 82, "Apache Airflow DAG (offerpulse_e2e_dag.py)", "FileSensor → Ingest → DLQ Gate (>15%) → dbt TaskGroup → Bandit Refresh", icon="apacheairflow", extra_icon="docker", title_size=12, sub_size=10)
    add_icon_card(594, 718, 514, 82, "Databricks Free Edition (Unity Catalog)", "01_bronze_ingest_dlq.py → 02_silver_sessionize_merge.py → dbt --target databricks", icon="databricks", extra_icon="apachespark", fill="#FFF9DB", title_size=12, sub_size=9)
    add_icon_card(1136, 718, 536, 82, "GitHub Actions CI + Render Docker Hosting", "ruff (0) → pytest (14/14) → dbt build (36/36 full+incr) → vite build", icon="githubactions", extra_icon="render", fill="#EBFBEE", title_size=12, sub_size=10)

    # Arrows
    for sy in (243, 351, 459):
        add_arrow([(290, sy), (340, sy), (340, 261), (414, 261)])
    add_arrow([(290, 573), (350, 573), (350, 286), (414, 286)], dashed=True, color="#6C757D")

    add_arrow([(509, 322), (509, 358)], color="#2D6A4F", width=3, label="valid+flag", label_pos=(556, 340), label_fill="#EBFBEE")
    add_arrow([(414, 273), (368, 273), (368, 565), (378, 565)], color="#C92A2A", width=3, label="tech DLQ", label_pos=(370, 444), label_fill="#FFE3E3")

    add_arrow([(640, 420), (684, 420), (684, 258), (730, 258)], width=3, label="MERGE", label_pos=(684, 336), label_fill="#D3F9D8")
    add_arrow([(847, 312), (847, 340)])

    add_arrow([(964, 258), (1012, 258), (1012, 224), (1289, 224), (1289, 232)])
    add_arrow([(964, 397), (1018, 397), (1018, 469), (1052, 469)])
    add_arrow([(964, 535), (1006, 535), (1006, 275), (1052, 275)], dashed=True, color="#2D6A4F", label="SCD2", label_pos=(1006, 422), label_fill="#EBFC68")

    add_arrow([(1127, 318), (1174, 352)])
    add_arrow([(1289, 318), (1242, 352)])
    add_arrow([(1208, 414), (1208, 428)])
    add_arrow([(1128, 510), (1128, 524)], color="#E67700")
    add_arrow([(1288, 510), (1288, 524)], color="#2D6A4F")

    add_arrow([(1364, 565), (1404, 565), (1404, 267), (1450, 267)], width=3)
    add_arrow([(1364, 565), (1412, 565), (1412, 396), (1450, 396)])
    add_arrow([(1562, 328), (1562, 352)])
    add_arrow([(1562, 440), (1562, 464)])

    add_arrow([(309, 718), (309, 662)], dashed=True, color="#495057")
    add_arrow([(851, 718), (851, 662)], dashed=True, color="#495057")
    add_arrow([(1404, 718), (1404, 662)], dashed=True, color="#495057")

    # Legend + footer
    add_rect(32, 834, 640, 34, fill="#FFFFFF", stroke="#1C1C1C", stroke_width=1.5)
    add_arrow([(48, 851), (92, 851)], color="#1C1C1C", width=2)
    add_text(100, 844, "Live data flow", font_size=11)
    add_arrow([(204, 851), (248, 851)], color="#2D6A4F", dashed=True, width=2)
    add_text(256, 844, "Template / SCD2 / Orch.", font_size=11)
    add_arrow([(420, 851), (464, 851)], color="#C92A2A", width=3)
    add_text(472, 844, "Technical DLQ ONLY", font_size=11)
    add_text(692, 844, "*ADF templates in infra/adf/ (zero Azure spend).  Synthetic D2C data.  v1.3: 1,804 = 923 + 0 + 881.", font_size=11, color="#5F5F59", max_w=990)

    return {
        "type": "excalidraw",
        "version": 2,
        "source": "https://excalidraw.com",
        "elements": ELEMENTS,
        "appState": {"gridSize": 20, "viewBackgroundColor": "#FAF9F5"},
        "files": FILES,
    }


def main() -> None:
    out_path = Path(__file__).resolve().parent.parent / "OfferPulse_Architecture.excalidraw"
    doc = build_diagram()
    out_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    imgs = sum(1 for e in doc["elements"] if e["type"] == "image")
    print(f"Wrote {out_path.name} | {len(doc['elements'])} els | {imgs} icons | {len(doc['files'])} files | {out_path.stat().st_size/1024:.1f} KB")


if __name__ == "__main__":
    main()
