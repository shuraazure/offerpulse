"""Generate 4 v1.3 deep-dive Excalidraw v2 architecture diagrams in docs/arch/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_excalidraw as gx

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "arch"


def _reset() -> None:
    gx.ELEMENTS.clear()
    gx.FILES.clear()
    gx._COUNTER = 0


def _header(title: str, subtitle: str, logos: list[str], badge_icon: str = "star", width: int = 1480) -> None:
    gx.add_rect(40, 22, width, 90, fill="#EBFC68", stroke="#1C1C1C", stroke_width=2, roundness=0, roughness=0)
    gx.add_rect(32, 14, width, 90, fill="#FFFFFF", stroke="#1C1C1C", stroke_width=2, roundness=0, roughness=1)
    gx.add_icon(badge_icon, 50, 31, size=54)
    gx.add_text(120, 28, title, font_size=28, max_w=860)
    gx.add_text(120, 67, subtitle, font_size=12, color="#495057", max_w=880)
    lx = 32 + width - len(logos) * 46 - 16
    for k in logos:
        gx.add_icon(k, lx, 38, size=38)
        lx += 46


def _save(filename: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = {
        "type": "excalidraw",
        "version": 2,
        "source": "https://excalidraw.com",
        "elements": list(gx.ELEMENTS),
        "appState": {"gridSize": 20, "viewBackgroundColor": "#FAF9F5"},
        "files": dict(gx.FILES),
    }
    p = OUT_DIR / filename
    p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    imgs = sum(1 for e in doc["elements"] if e["type"] == "image")
    print(f"Wrote {p.name:42s} | {len(doc['elements']):3d} els | {imgs:2d} icons | {p.stat().st_size/1024:.1f} KB")


def build_01_bronze_dlq() -> None:
    _reset()
    _header(
        "Layer 01 — Technical DLQ vs. Business Policy Anomalies (v1.3)",
        "Offer-aware caps (B2G1=33.4%, others=30%), P&L-preserving policy flags, late-arriving SKUs & <50ms bot quarantine",
        ["adf", "python", "pydantic", "apachespark", "delta", "databricks"],
        badge_icon="shield_x",
    )

    gx.add_zone("01", "Raw Event Producers", 32, 140, 316, 520, fill="#FFE8CC", shadow_fill="#E8590C", header_icon="bag")
    gx.add_icon_card(50, 198, 280, 92, "Storefront Lab (Browser)", "desktop_hover: onMouseEnter/Leave\nignores hidden tabs & <50ms fly-bys", icon="bag", extra_icon="timer")
    gx.add_icon_card(50, 308, 280, 92, "Traffic Sim (4 Segments)", "85% mobile_viewport dwell events\n1,804 sessions + chaos payloads", icon="users", extra_icon="python")
    gx.add_icon_card(50, 418, 280, 92, "Courier RTO Webhooks", "rto_update arrives +36h to +120h\n+ processing-time ingested_at", icon="truck")
    gx.add_icon_card(50, 528, 280, 106, "ADF Metadata-Driven*", "Lookup config_sample_metadata.json\nForEach parallel Copy → Bronze Parquet\n(template only · zero Azure spend)", icon="adf", fill="#FFF4E6", stroke_style="dashed", shadow=False, sub_size=9)

    gx.add_zone("02", "Contract Gate (v1.2/v1.3)", 404, 140, 360, 520, fill="#F1F3F5", shadow_fill="#495057", header_icon="pydantic")
    gx.add_diamond(484, 194, 200, 100, "1. Technical Check\nschema · ₹>0 · ts", fill="#EBFC68", font_size=11)
    gx.add_diamond(484, 318, 200, 100, "2. Bot / Click Check\ndwell≥50ms · SKU", fill="#B9C2DE", font_size=11)
    gx.add_diamond(484, 442, 200, 106, "3. Offer Policy Cap\nB2G1≤33.4% · ≤30%", fill="#FFD8A8", font_size=10)
    gx.add_pill(430, 578, 308, 34, "Mirrored in PySpark 01_bronze_ingest_dlq.py", fill="#FFFFFF", font_size=10)
    gx.add_icon("apachespark", 418, 198, size=34)

    gx.add_zone("03", "Two Separate Outputs!", 820, 140, 386, 520, fill="#EBFBEE", shadow_fill="#2D6A4F", header_icon="delta")
    gx.add_icon_card(842, 198, 342, 102, "bronze.events (Clean Valid)", "Delta Lake _delta_log/\nIncl. all 28 legitimate B2G1 33.3%!", icon="delta", extra_icon="databricks")
    gx.add_icon_card(842, 318, 342, 114, "Flagged → Silver + Ops P&L!", "4 stacked 42.9% orders STAY in P&L\npolicy_breach_flag = true\nUNKNOWN_SKU → inferred dim_product", icon="warn", fill="#FFF9DB", stroke="#E67700", sub_size=9)
    gx.add_rect(842, 452, 342, 186, fill="#FFE3E3", stroke="#C92A2A", stroke_width=2)
    gx.add_icon("shield_x", 856, 464, size=34)
    gx.add_text(900, 470, "bronze.dlq (Technical ONLY · 55 rows)", font_size=13, color="#7F1D1D", max_w=274)
    reasons = [
        ("INVALID_AMOUNT: 43", "negative cart ₹ / zero gross"),
        ("UNKNOWN_SKU: 6", "non-purchase click noise"),
        ("SCHEMA_DRIFT: 3", "extra fields / rogue SDK"),
        ("BOT_SPEED_ANOMALY: 3", "offer_hover dwell_ms < 50ms"),
    ]
    ry = 510
    for code, desc in reasons:
        gx.add_pill(856, ry, 166, 24, code, fill="#FFC9C9", color="#7F1D1D", font_size=8)
        gx.add_text(1030, ry + 4, desc, font_size=9, color="#7F1D1D", max_w=146)
        ry += 30

    gx.add_zone("04", "Guardrail & Ops", 1262, 140, 250, 520, fill="#C5CCE8", shadow_fill="#1C1C1C", header_icon="apacheairflow")
    gx.add_icon_card(1280, 206, 214, 116, "Airflow DLQ Gate", "If dlq / received > 15%:\nFAIL task + alert hook\nBlocks Gold serving!", icon="apacheairflow", fill="#FFF9DB", sub_size=9)
    gx.add_icon_card(1280, 348, 214, 116, "mart_ops_anomalies", "Finance/Ops alert feed:\nONLY 4 genuine stacked\n42.9% orders (0 B2G1!)", icon="warn", sub_size=9)
    gx.add_icon_card(1280, 490, 214, 116, "P&L Reconciliation", "Real orders NEVER drop;\nexcluded strictly from\nbandit training set!", icon="shield_ok", fill="#EBFBEE", sub_size=9)

    for y in (244, 354, 464, 581):
        gx.add_arrow([(330, y), (378, y), (378, 244), (484, 244)], dashed=(y == 581), color="#6C757D" if y == 581 else "#1C1C1C")
    gx.add_arrow([(584, 294), (584, 318)], color="#2D6A4F")
    gx.add_arrow([(584, 418), (584, 442)], color="#2D6A4F")
    gx.add_arrow([(684, 495), (792, 495), (792, 249), (842, 249)], color="#2D6A4F", width=3, label="pass", label_pos=(792, 345), label_fill="#EBFBEE")
    gx.add_arrow([(684, 495), (776, 495), (776, 375), (842, 375)], color="#E67700", width=3, label="flag", label_pos=(776, 434), label_fill="#FFF9DB")
    gx.add_arrow([(684, 244), (742, 244), (742, 540), (842, 540)], color="#C92A2A", width=2)
    gx.add_arrow([(684, 368), (742, 368), (742, 540), (842, 540)], color="#C92A2A", width=2)
    gx.add_arrow([(1184, 375), (1280, 406)], color="#E67700", width=2)
    gx.add_arrow([(1184, 540), (1280, 264)], color="#C92A2A", dashed=True, width=2, label=">15%?", label_pos=(1228, 330), label_fill="#FFE3E3")
    gx.add_arrow([(1184, 249), (1280, 548)], color="#2D6A4F", width=2)

    gx.add_text(40, 686, "v1.3 Principle: Technical DLQ rejects broken/bot data; real cleared orders violating policy stay in Finance P&L and bypass bandit training.", font_size=12, color="#495057")
    _save("01_Ingestion_Contract_DLQ.excalidraw")


def build_02_silver_scd2() -> None:
    _reset()
    _header(
        "Layer 02 — Native Delta MERGE, ingested_at Watermark & SCD2 (v1.3)",
        "delta-rs DeltaTable.merge(), check-strategy SCD2 + 1970 clamp, arg_max/max_by tie-breaking & cart-lock PIT anchor",
        ["delta", "databricks", "apachespark", "dbt", "duckdb"],
        badge_icon="scd2",
    )

    gx.add_zone("01", "Bronze & Catalogs", 32, 140, 270, 510, fill="#ECEEF2", shadow_fill="#495057", header_icon="delta")
    gx.add_icon_card(50, 204, 234, 102, "bronze.events", "May hold retried dupes\n& flagged policy breaches\n(same event_id)", icon="delta")
    gx.add_icon_card(50, 336, 234, 106, "raw_products", "8 SKUs + inferred unknown\ngst_rate: 5% shampoo\n18% styling (GST 2.0)", icon="tag", sub_size=9)
    gx.add_icon_card(50, 472, 234, 114, "raw_offers", "discount_pct, min_cart,\nmax_allowed_discount_pct\n(B2G1=33.4%, rest=30%)", icon="scd2", fill="#EBFC68", sub_size=9)

    gx.add_zone("02", "Silver Layer (Zero RAM Dedup)", 354, 140, 378, 510, fill="#D3F9D8", shadow_fill="#2D6A4F", header_icon="databricks")
    gx.add_icon_card(374, 204, 338, 100, "silver.events (DeltaTable.merge)", "Native delta-rs MERGE ON event_id\nMatches PySpark 02_silver_sessionize_merge.py\nZero O(N) Python RAM set scan!", icon="delta", extra_icon="apachespark", sub_size=9)
    gx.add_icon_card(374, 326, 338, 100, "raw_orders (SKU COGS explode)", "explode(items) JOIN raw_products ON sku\nPreserves policy_breach_flag & is_unknown_sku", icon="table", extra_icon="rupee", sub_size=9)
    gx.add_icon_card(374, 448, 338, 104, "stg_rto_updates (Processing Time!)", "Latest webhook per order_id (rto_event_ts DESC)\nIncremental watermark uses ingested_at\n(catches 4-day courier outage backfills!)", icon="truck", sub_size=9)
    gx.add_pill(394, 578, 298, 30, "fct_orders_net_margin: 7d + ingested_at - 1h", fill="#FFFFFF", color="#2D6A4F", font_size=10)

    gx.add_zone("03", "Hardened SCD2 (check)", 786, 140, 368, 510, fill="#FFF9DB", shadow_fill="#E67700", header_icon="dbt")
    gx.add_pill(808, 198, 324, 26, "strategy='check' (no updated_at dependency!)", fill="#1C1C1C", color="#EBFC68", font_size=9)

    gx.add_rect(808, 244, 324, 92, fill="#F1F3F5", stroke="#1C1C1C", stroke_width=2)
    gx.add_pill(820, 254, 114, 22, "v1 CLAMPED", fill="#FFC9C9", color="#7F1D1D", font_size=9)
    gx.add_text(944, 257, "PCT_15 — 15% ≥ ₹499", font_size=11, max_w=178)
    gx.add_text(820, 290, "valid_from: 1970-01-01 (clamped!)\nvalid_to:   2026-12-24 10:05:12", font_size=10, color="#495057", max_w=296)

    gx.add_rect(808, 356, 324, 92, fill="#EBFC68", stroke="#1C1C1C", stroke_width=2)
    gx.add_pill(820, 366, 94, 22, "v2 CURRENT", fill="#2D6A4F", color="#FFFFFF", font_size=9)
    gx.add_text(924, 369, "PCT_15 — 12% ≥ ₹699", font_size=11, max_w=196)
    gx.add_text(820, 402, "valid_from: 2026-12-24 10:05:12\nvalid_to:   NULL  (∞ active)", font_size=10, color="#1C1C1C", max_w=296)

    gx.add_rect(808, 472, 324, 144, fill="#FFFFFF", stroke="#1C1C1C", stroke_width=2, stroke_style="dashed")
    gx.add_icon("shield_ok", 822, 488, size=32)
    gx.add_text(864, 491, "Cart-Lock PIT Alignment", font_size=13, max_w=244)
    gx.add_text(
        824, 530,
        "BOTH fct_sessions & fct_orders\njoin on session_start_ts!\n11:55 AM session → 12:05 PM buy\nstays on SAME promo version!",
        font_size=10, color="#495057", max_w=294,
    )

    gx.add_zone("04", "Enriched Core", 1208, 140, 304, 510, fill="#C5CCE8", shadow_fill="#1C1C1C", header_icon="timer")
    gx.add_icon_card(1226, 206, 268, 122, "int_sessions", "30-min gap (LAG)\narg_max / max_by last-touch\ncontext_bucket (observable)\nhover dwell + toggles", icon="timer", sub_size=9)
    gx.add_diamond(1280, 356, 160, 90, "PIT Join\n1970 clamp", fill="#EBFC68", font_size=11)
    gx.add_icon_card(1226, 478, 268, 126, "fct_sessions &\nfct_orders_net_margin", "INCREMENTAL MERGE\non_schema_change=sync\nassert_no_orphan_offer_pit", icon="star", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", title_size=11, sub_size=9)

    gx.add_arrow([(284, 255), (374, 254)], width=3, label="MERGE", label_pos=(329, 240), label_fill="#D3F9D8")
    gx.add_arrow([(543, 304), (543, 326)], width=2)
    gx.add_arrow([(284, 389), (374, 376)], width=2)
    gx.add_arrow([(543, 304), (366, 304), (366, 500), (374, 500)], width=2)
    gx.add_arrow([(284, 529), (336, 529), (336, 566), (758, 566), (758, 290), (808, 290)], dashed=True, color="#E67700", width=2)
    gx.add_arrow([(970, 336), (970, 356)], width=2)
    gx.add_arrow([(712, 254), (746, 254), (746, 126), (1182, 126), (1182, 267), (1226, 267)], width=2)
    gx.add_arrow([(1360, 328), (1360, 356)], width=2)
    gx.add_arrow([(1132, 402), (1280, 401)], dashed=True, color="#2D6A4F", width=2)
    gx.add_arrow([(1360, 446), (1360, 478)], width=3)

    gx.add_text(40, 686, "v1.3 fixes: Native delta-rs MERGE, processing-time ingested_at watermark, check-strategy SCD2, 1970 clamp, arg_max/max_by & cart-lock PIT.", font_size=12, color="#495057")
    _save("02_Silver_Dedup_LateRTO_SCD2.excalidraw")


def build_03_gold_bandit() -> None:
    _reset()
    _header(
        "Layer 03 — Gold Star Schema, GST 2.0 Waterfall & 2-Stage Bandit (v1.3)",
        "Cohort-gated 881/178 training set, 18% GST (+ HSN 3305 5% col), prepaid 2% PG RTO & Contextual vs Oracle split",
        ["dbt", "duckdb", "databricks", "python", "fastapi", "react"],
        badge_icon="rupee",
    )

    gx.add_zone("01", "Gold Star Schema (18m · 36t)", 32, 140, 468, 514, fill="#FAF9F5", shadow_fill="#1C1C1C", header_icon="star")
    gx.add_icon_card(52, 200, 204, 76, "dim_product", "8 SKUs + inferred\ngst_rate: 5% / 18%", icon="bag", title_size=12, sub_size=9)
    gx.add_icon_card(272, 200, 208, 76, "dim_offer_scd2", "check · 1970 clamp\nmax_allowed_disc", icon="scd2", fill="#EBFC68", title_size=12, sub_size=9)
    gx.add_icon_card(52, 290, 204, 76, "dim_customer", "tier · ever_hunted\nfirst/last seen", icon="users", title_size=12, sub_size=9)
    gx.add_icon_card(272, 290, 208, 76, "dim_creator_code", "handle · hook style\ncommission tier", icon="tag", title_size=12, sub_size=9)

    gx.add_icon_card(52, 382, 428, 86, "fct_orders_net_margin (INCR MERGE)", "1,804 sessions · 362 orders · 36/36 dbt tests\n100% Finance P&L incl. 4 stacked breach orders", icon="star", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", extra_icon="shield_ok", title_size=11, sub_size=9)

    gx.add_icon_card(52, 484, 204, 72, "mart_ops_\nanomalies", "4 genuine 42.9%\nstacked orders", icon="warn", fill="#FFF9DB", title_size=11, sub_size=9)
    gx.add_icon_card(272, 484, 208, 72, "mart_offer_\ntiming", "p50/p90 latency\n85% mobile dwell", icon="timer", fill="#C5CCE8", title_size=11, sub_size=9)
    gx.add_icon_card(52, 570, 428, 66, "mart_bandit_training_set (COHORT ≥120h)", "923 immature + 0 mature breach + 881 clean = 1,804!", icon="shield_ok", fill="#D3F9D8", title_size=11, sub_size=9)

    gx.add_zone("02", "Indian D2C ₹ Waterfall", 550, 140, 420, 514, fill="#FFE8CC", shadow_fill="#E8590C", header_icon="rupee")
    gx.add_pill(572, 196, 376, 26, "GST 2.0 (Sept 2025): HSN 3305 Shampoo=5%, Styling=18%", fill="#FFFFFF", font_size=9)
    wf = [
        ("+ Gross MRP + Ship Rev (<₹699: +₹59)", "#D3F9D8", "#1C1C1C"),
        ("− Discount (B2G1≤33.4% · rest≤30%)", "#FFF9DB", "#1C1C1C"),
        ("− 18% GST Stripped (₹65,407 total!)", "#F7D6E0", "#1C1C1C"),
        ("− Base COGS + Free Mini COGS (₹62)", "#FFF9DB", "#1C1C1C"),
        ("− Fwd ₹68 + PG 2% / COD ₹32 + Comm*", "#E7F5FF", "#1C1C1C"),
        ("⚡ RTO: +₹78 rev +₹28 dmg (+2% PG!)", "#FFC9C9", "#7F1D1D"),
    ]
    wy = 238
    for label, bg, fg in wf:
        gx.add_rect(572, wy, 376, 44, fill=bg, stroke="#1C1C1C", stroke_width=1.8)
        gx.add_text(584, wy + 13, label, font_size=10, color=fg, max_w=354)
        wy += 54
    gx.add_icon_card(572, 570, 376, 62, "COD RTO: −₹206  |  Prepaid: −(₹174 + 2% PG)", "*0% creator comm. on RTO · Net P&L ₹1,39,558", icon="truck", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", title_size=10, sub_size=9, shadow=False)

    gx.add_zone("03", "Two-Stage Contextual Bandit", 1020, 140, 492, 514, fill="#C5CCE8", shadow_fill="#1C1C1C", header_icon="target")
    gx.add_icon_card(1042, 204, 448, 92, "1. Zero-Inflated Posterior (2,000 MC draws)", "Stage 1: CVR  p ~ Beta(1.5 + k, 8.5 + n−k)\nStage 2: Margin|conv  m ~ Normal(μ_n, σ_n²)", icon="target", fill="#FFFFFF", sub_size=9)
    gx.add_icon_card(1042, 314, 448, 98, "2. Two Serving Moments (ZERO Leakage!)", "Page-load offer: is_new, channel, device, tier\nIn-session nudge: real-time context_bucket\n(new_instant / comparing / hesitating / returning)", icon="timer", fill="#EBFC68", sub_size=9)
    gx.add_icon_card(1042, 430, 448, 84, "3. Protected 10% NO_DISCOUNT Holdout Floor", "Causal baseline stays alive permanently so\nuplift & discount bleed never go unmeasured", icon="shield_ok", fill="#EBFBEE", sub_size=9)
    gx.add_icon_card(1042, 532, 448, 100, "4. Oracle Benchmark (Sim-Only Upper Bound)", "segment_truth: 2/4 match at n=881 mature\n₹18.10 vs ₹135.85 regret (+₹1,17,750/1k imps!)\nCREATOR_25: 27.0% CVR, worst ₹48.9/imp!", icon="react", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", sub_size=9)

    gx.add_arrow([(264, 382), (264, 366)], width=1)
    gx.add_arrow([(154, 468), (154, 484)], color="#E67700", width=2)
    gx.add_arrow([(374, 468), (374, 484)], width=2)
    gx.add_arrow([(264, 556), (264, 570)], color="#2D6A4F", width=2)
    gx.add_arrow([(480, 425), (572, 425)], width=3, color="#E8590C", label="waterfall", label_pos=(526, 408), label_fill="#FFE8CC")
    gx.add_arrow([(480, 603), (526, 603), (526, 668), (1266, 668), (1266, 632)], width=3, label="881 clean mature → posterior", label_pos=(890, 668), label_fill="#EBFC68")
    gx.add_arrow([(1266, 296), (1266, 314)], width=2)
    gx.add_arrow([(1266, 412), (1266, 430)], width=2)
    gx.add_arrow([(1266, 514), (1266, 532)], width=2)

    gx.add_text(40, 694, "Reconciliation (v1.3 single seed=42): 1,804 = 923 immature + 0 mature breach + 881 training  |  362 = 184 + 0 + 178  |  B2G1 uncensored = ₹131.6/imp.", font_size=12, color="#495057")
    _save("03_Gold_Margin_Timing_Bandit.excalidraw")


def build_04_orchestration_scale() -> None:
    _reset()
    _header(
        "Layer 04 — Airflow DAG, CI/CD & 100× Scale-Up Path (v1.3)",
        "Separate Airflow tasks (granular retries/SLAs) vs atomic dbt build in UI · 14/14 pytest · 36/36 dbt full + incremental",
        ["apacheairflow", "docker", "githubactions", "render", "databricks", "apachespark"],
        badge_icon="apacheairflow",
    )

    gx.add_zone("01", "Apache Airflow DAG (offerpulse_e2e_dag.py • @hourly • retries=2 w/ exp backoff)", 32, 140, 1480, 188, fill="#E8F4FF", shadow_fill="#017CEE", header_icon="apacheairflow")
    dag_tasks = [
        ("FileSensor", "wait_for_landing\nreschedule mode", "adf", "#FFFFFF"),
        ("Ingest + DLQ", "delta-rs MERGE +\npolicy flags", "pydantic", "#FFFFFF"),
        ("DLQ Spike Gate", "fail if >15%\nSlack alert hook", "shield_x", "#FFE3E3"),
        ("dbt snapshot", "check-SCD2 +\n1970 clamp", "scd2", "#EBFC68"),
        ("dbt run", "18 models (incr\ningested_at)", "dbt", "#FFFFFF"),
        ("dbt test", "36 hard gates\n(blocks serving)", "shield_ok", "#EBFBEE"),
        ("Bandit Refresh", "2-stage ≥120h\nContextual+Oracle", "target", "#C5CCE8"),
    ]
    tx = 52
    for idx, (t, s, ic, bg) in enumerate(dag_tasks):
        gx.add_icon_card(tx, 206, 192, 92, t, s, icon=ic, fill=bg, title_size=12, sub_size=9)
        if idx < len(dag_tasks) - 1:
            gx.add_arrow([(tx + 192, 252), (tx + 210, 252)], width=2, color="#017CEE")
        tx += 210

    gx.add_zone("02", "CI/CD & Zero-Cost Live Demo", 32, 366, 610, 294, fill="#EBFBEE", shadow_fill="#2D6A4F", header_icon="githubactions")
    gx.add_icon_card(54, 428, 270, 92, "ruff + pytest (14/14)", "B2G1 33.3% pass · 40.8% breach\nDelta MERGE · 2-stage · API", icon="python", extra_icon="githubactions", title_size=11, sub_size=9)
    gx.add_icon_card(348, 428, 270, 92, "dbt build + vite build", "36/36 tests (full + incremental)\nstrict tsc -b · 0 warnings", icon="dbt", extra_icon="react", title_size=11, sub_size=9)
    gx.add_icon_card(54, 542, 564, 92, "Single-Container Docker → Render Free Tier", "Node 22 → Python 3.12 · Makefile cross-platform CLI\nhealthCheckPath: /api/health • Zero PAT exposed publicly", icon="docker", extra_icon="render", fill="#1C1C1C", title_color="#EBFC68", sub_color="#FAF9F5", sub_size=10)
    gx.add_arrow([(189, 520), (189, 542)], width=2, color="#2D6A4F")
    gx.add_arrow([(483, 520), (483, 542)], width=2, color="#2D6A4F")

    gx.add_zone("03", "100× Production Scale-Up Blueprint", 684, 366, 828, 294, fill="#FFF9DB", shadow_fill="#1C1C1C", header_icon="databricks")
    swaps = [
        ("Ingestion", "FastAPI direct batch ingest", "Kafka / Event Hubs + Auto Loader", "adf"),
        ("Lakehouse", "Local delta-rs (DeltaTable.merge)", "ADLS Gen2 / S3 + Unity Catalog", "delta"),
        ("SQL + GST", "DuckDB OLAP (/1.18 order-level)", "Databricks SQL + SKU-line GST", "duckdb"),
        ("Orchestration", "Hourly Docker Compose Airflow", "Managed Airflow / Databricks Jobs", "apacheairflow"),
        ("Bandit Serving", "Batch 2-stage MC refresh", "Redis Feature Store + Online LinUCB", "target"),
    ]
    sy = 426
    gx.add_pill(704, sy - 4, 148, 24, "LAYER", fill="#1C1C1C", color="#EBFC68", font_size=9)
    gx.add_pill(862, sy - 4, 280, 24, "LIVE DEMO ($0, 1 URL)", fill="#F1F3F5", color="#1C1C1C", font_size=9)
    gx.add_pill(1194, sy - 4, 298, 24, "AT 100× SCALE", fill="#EBFC68", color="#1C1C1C", font_size=9)
    sy += 30
    for layer, cur, nxt, ic in swaps:
        gx.add_icon(ic, 704, sy + 2, size=28)
        gx.add_text(740, sy + 9, layer, font_size=12, max_w=112)
        gx.add_rect(862, sy, 280, 32, fill="#FFFFFF", stroke="#1C1C1C", stroke_width=1.5)
        gx.add_text(874, sy + 8, cur, font_size=9, color="#495057", max_w=260)
        gx.add_arrow([(1142, sy + 16), (1194, sy + 16)], width=2, color="#2D6A4F")
        gx.add_rect(1194, sy, 298, 32, fill="#D3F9D8", stroke="#2D6A4F", stroke_width=1.5)
        gx.add_text(1206, sy + 8, nxt, font_size=9, color="#1C1C1C", max_w=280)
        sy += 40

    gx.add_text(40, 688, "Web app runs atomic dbt build; Airflow splits snapshot → run → test for task-level retries & SLA alerting. APPLICATION_KIT.md is gitignored.", font_size=12, color="#495057")
    _save("04_Orchestration_CI_ScaleUp.excalidraw")


if __name__ == "__main__":
    build_01_bronze_dlq()
    build_02_silver_scd2()
    build_03_gold_bandit()
    build_04_orchestration_scale()
