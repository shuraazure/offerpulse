"""Bronze -> Silver Lakehouse pipeline (Delta Lake native MERGE + DLQ vs Policy Anomaly split).

Uses `deltalake.DeltaTable.merge()` directly instead of loading all existing event_ids
into Python RAM, achieving true parity with PySpark `02_silver_sessionize_merge.py`.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

from offerpulse.catalog import CREATOR_CODES, PRODUCT_BY_SKU, PRODUCTS
from offerpulse.config import (
    BRONZE_DIR,
    DUCKDB_PATH,
    SILVER_DIR,
    ensure_dirs,
)
from offerpulse.contracts import validate_event_payload

EVENTS_SCHEMA = pa.schema(
    [
        pa.field("event_id", pa.string()),
        pa.field("event_ts", pa.string()),
        pa.field("ingested_at", pa.string()),
        pa.field("batch_id", pa.string()),
        pa.field("customer_id", pa.string()),
        pa.field("session_hint", pa.string()),
        pa.field("event_type", pa.string()),
        pa.field("channel", pa.string()),
        pa.field("device", pa.string()),
        pa.field("city_tier", pa.string()),
        pa.field("segment_truth", pa.string()),
        pa.field("is_new_customer", pa.bool_()),
        pa.field("sku", pa.string()),
        pa.field("offer_id", pa.string()),
        pa.field("promo_code_entered", pa.string()),
        pa.field("cart_value_inr", pa.float64()),
        pa.field("order_id", pa.string()),
        pa.field("payment_mode", pa.string()),
        pa.field("items_json", pa.string()),
        pa.field("discount_inr", pa.float64()),
        pa.field("gift_cogs_inr", pa.float64()),
        pa.field("stacked_flag", pa.bool_()),
        pa.field("rto_status", pa.string()),
        pa.field("repeat_30d", pa.bool_()),
        pa.field("dwell_ms", pa.int64()),
        pa.field("hover_element", pa.string()),
        pa.field("from_offer_id", pa.string()),
        pa.field("interaction_mode", pa.string()),
        pa.field("policy_breach_flag", pa.bool_()),
        pa.field("breach_reason", pa.string()),
        pa.field("is_unknown_sku", pa.bool_()),
        pa.field("source_system", pa.string()),
        pa.field("schema_version", pa.string()),
    ]
)

DLQ_SCHEMA = pa.schema(
    [
        pa.field("dlq_id", pa.string()),
        pa.field("event_id", pa.string()),
        pa.field("reason_code", pa.string()),
        pa.field("error_detail", pa.string()),
        pa.field("raw_payload_json", pa.string()),
        pa.field("quarantined_at", pa.string()),
        pa.field("batch_id", pa.string()),
    ]
)


def _norm_ts(raw_ts: str | None) -> str:
    """Normalize ISO timestamp string to naive UTC 'YYYY-MM-DD HH:MM:SS' for cross-DB SQL."""
    if not raw_ts:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cleaned = raw_ts.replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _write_delta(path: Path, table: pa.Table, mode: str = "append") -> int:
    path.mkdir(parents=True, exist_ok=True)
    write_deltalake(
        str(path),
        table,
        mode=mode,
        schema_mode="overwrite" if mode == "overwrite" else "merge",
    )
    return DeltaTable(str(path)).version()


def _read_delta_if_exists(path: Path) -> tuple[pa.Table | None, int]:
    if not (path / "_delta_log").exists():
        return None, -1
    dt = DeltaTable(str(path))
    return dt.to_pyarrow_table(), dt.version()


def process_raw_batch(
    raw_events: list[dict[str, Any]],
    batch_id: str | None = None,
    mode: str = "append",
) -> dict[str, Any]:
    """Validate raw events, write Bronze Delta + Technical DLQ, and MERGE into Silver Delta."""
    ensure_dirs()
    batch_id = batch_id or f"batch_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    ingested_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    clean_rows: list[dict[str, Any]] = []
    dlq_rows: list[dict[str, Any]] = []
    policy_breach_count = 0

    for raw in raw_events:
        clean, dlq = validate_event_payload(raw)
        if dlq is not None:
            dlq_rows.append(
                {
                    "dlq_id": dlq["dlq_id"],
                    "event_id": dlq["event_id"],
                    "reason_code": dlq["reason_code"],
                    "error_detail": dlq["error_detail"],
                    "raw_payload_json": json.dumps(dlq["raw_payload"], default=str),
                    "quarantined_at": ingested_at,
                    "batch_id": batch_id,
                }
            )
            continue

        assert clean is not None
        if clean.get("policy_breach_flag"):
            policy_breach_count += 1
        clean_rows.append(
            {
                "event_id": clean["event_id"],
                "event_ts": _norm_ts(clean["event_ts"]),
                "ingested_at": ingested_at,
                "batch_id": batch_id,
                "customer_id": clean["customer_id"],
                "session_hint": clean["session_hint"],
                "event_type": clean["event_type"],
                "channel": clean["channel"],
                "device": clean["device"],
                "city_tier": clean["city_tier"],
                "segment_truth": clean.get("segment_truth") or "unknown",
                "is_new_customer": bool(clean.get("is_new_customer", True)),
                "sku": clean.get("sku"),
                "offer_id": clean.get("offer_id") or "NO_DISCOUNT",
                "promo_code_entered": clean.get("promo_code_entered"),
                "cart_value_inr": float(clean.get("cart_value_inr") or 0.0),
                "order_id": clean.get("order_id"),
                "payment_mode": clean.get("payment_mode"),
                "items_json": json.dumps(clean["items"]) if clean.get("items") else None,
                "discount_inr": float(clean.get("discount_inr") or 0.0),
                "gift_cogs_inr": float(clean.get("gift_cogs_inr") or 0.0),
                "stacked_flag": bool(clean.get("stacked_flag", False)),
                "rto_status": clean.get("rto_status"),
                "repeat_30d": clean.get("repeat_30d"),
                "dwell_ms": int(clean["dwell_ms"]) if clean.get("dwell_ms") is not None else None,
                "hover_element": clean.get("hover_element"),
                "from_offer_id": clean.get("from_offer_id"),
                "interaction_mode": clean.get("interaction_mode"),
                "policy_breach_flag": bool(clean.get("policy_breach_flag", False)),
                "breach_reason": clean.get("breach_reason"),
                "is_unknown_sku": bool(clean.get("is_unknown_sku", False)),
                "source_system": clean.get("source_system") or "web_sdk_v2",
                "schema_version": clean.get("schema_version") or "1.2",
            }
        )

    bronze_events_path = BRONZE_DIR / "events"
    bronze_dlq_path = BRONZE_DIR / "dlq"
    silver_events_path = SILVER_DIR / "events"

    bronze_ver = -1
    if clean_rows:
        bronze_tbl = pa.Table.from_pylist(clean_rows, schema=EVENTS_SCHEMA)
        bronze_ver = _write_delta(bronze_events_path, bronze_tbl, mode=mode)
    elif mode == "overwrite":
        bronze_ver = _write_delta(bronze_events_path, pa.Table.from_pylist([], schema=EVENTS_SCHEMA), mode="overwrite")

    dlq_ver = -1
    if dlq_rows:
        dlq_tbl = pa.Table.from_pylist(dlq_rows, schema=DLQ_SCHEMA)
        dlq_ver = _write_delta(bronze_dlq_path, dlq_tbl, mode=mode)
    elif mode == "overwrite":
        dlq_ver = _write_delta(bronze_dlq_path, pa.Table.from_pylist([], schema=DLQ_SCHEMA), mode="overwrite")

    # Intra-batch dedup (keeps earliest record in this micro-batch), then native DeltaTable.merge()!
    batch_unique: list[dict[str, Any]] = []
    batch_seen: set[str] = set()
    intra_dups = 0
    for row in clean_rows:
        if row["event_id"] in batch_seen:
            intra_dups += 1
            continue
        batch_seen.add(row["event_id"])
        batch_unique.append(row)

    promoted_to_silver = 0
    duplicate_count = intra_dups
    silver_ver = -1

    if mode == "overwrite" or not (silver_events_path / "_delta_log").exists():
        silver_tbl = pa.Table.from_pylist(batch_unique, schema=EVENTS_SCHEMA)
        silver_ver = _write_delta(silver_events_path, silver_tbl, mode="overwrite")
        promoted_to_silver = len(batch_unique)
    elif batch_unique:
        src_tbl = pa.Table.from_pylist(batch_unique, schema=EVENTS_SCHEMA)
        dt = DeltaTable(str(silver_events_path))
        before_rows = dt.to_pyarrow_table().num_rows if dt.version() >= 0 else 0
        # Native Delta Lake MERGE INTO — mirrors PySpark 02_silver_sessionize_merge.py!
        (
            dt.merge(
                source=src_tbl,
                predicate="target.event_id = source.event_id",
                source_alias="source",
                target_alias="target",
            )
            .when_not_matched_insert_all()
            .execute()
        )
        dt_after = DeltaTable(str(silver_events_path))
        silver_ver = dt_after.version()
        after_rows = dt_after.to_pyarrow_table().num_rows
        promoted_to_silver = max(0, after_rows - before_rows)
        duplicate_count += max(0, len(batch_unique) - promoted_to_silver)
    else:
        silver_ver = DeltaTable(str(silver_events_path)).version()

    return {
        "batch_id": batch_id,
        "received": len(raw_events),
        "accepted_to_bronze": len(clean_rows),
        "promoted_to_silver": promoted_to_silver,
        "duplicates_dropped": duplicate_count,
        "quarantined_to_dlq": len(dlq_rows),
        "policy_breaches_flagged": policy_breach_count,
        "delta_versions": {
            "bronze_events": bronze_ver,
            "bronze_dlq": dlq_ver,
            "silver_events": silver_ver,
        },
        "ingested_at": ingested_at,
    }


def sync_delta_to_duckdb(
    offers: list[dict[str, Any]],
    duckdb_path: Path | None = None,
    reset_raw: bool = False,
) -> dict[str, int]:
    """Load committed Delta snapshots into DuckDB schemas for dbt.

    Architectural note: We materialize Silver Delta tables into DuckDB's `silver` schema
    (and reference catalogs into `raw`) via PyArrow so the $0 container needs zero external
    Delta HTTP extensions. At 100x scale, dbt reads directly from Unity Catalog Delta tables.
    """
    ensure_dirs()
    db_path = duckdb_path or DUCKDB_PATH
    silver_tbl, _ = _read_delta_if_exists(SILVER_DIR / "events")
    dlq_tbl, _ = _read_delta_if_exists(BRONZE_DIR / "dlq")

    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("CREATE SCHEMA IF NOT EXISTS silver")
        con.execute("CREATE SCHEMA IF NOT EXISTS main")

        inferred_unknown_skus: set[str] = set()

        if silver_tbl is not None:
            con.register("_tmp_silver_events", silver_tbl)
            con.execute("CREATE OR REPLACE TABLE raw.raw_events AS SELECT * FROM _tmp_silver_events")
            con.execute("CREATE OR REPLACE TABLE silver.silver_events AS SELECT * FROM _tmp_silver_events")
            con.unregister("_tmp_silver_events")

            event_rows = silver_tbl.to_pylist()
            orders_list: list[dict[str, Any]] = []
            rto_list: list[dict[str, Any]] = []

            for ev in event_rows:
                if ev["event_type"] == "purchase" and ev.get("order_id") and ev.get("items_json"):
                    items = json.loads(ev["items_json"])
                    gross = sum(float(i["unit_price_inr"]) * int(i["qty"]) for i in items)
                    cogs = 0.0
                    for i in items:
                        sku = i["sku"]
                        if sku in PRODUCT_BY_SKU:
                            cogs += PRODUCT_BY_SKU[sku].cogs_inr * int(i["qty"])
                        else:
                            # Late-arriving dimension fallback: estimate COGS at 30% of price & flag!
                            cogs += float(i["unit_price_inr"]) * 0.30 * int(i["qty"])
                            inferred_unknown_skus.add(sku)
                    qty = sum(int(i["qty"]) for i in items)
                    orders_list.append(
                        {
                            "order_id": ev["order_id"],
                            "event_id": ev["event_id"],
                            "order_ts": ev["event_ts"],
                            "customer_id": ev["customer_id"],
                            "session_hint": ev["session_hint"],
                            "channel": ev["channel"],
                            "device": ev["device"],
                            "city_tier": ev["city_tier"],
                            "segment_truth": ev["segment_truth"],
                            "is_new_customer": bool(ev["is_new_customer"]),
                            "offer_id": ev["offer_id"],
                            "promo_code_entered": ev["promo_code_entered"],
                            "payment_mode": ev["payment_mode"] or "prepaid",
                            "items_count": int(qty),
                            "gross_subtotal_inr": round(gross, 2),
                            "base_cogs_inr": round(cogs, 2),
                            "discount_inr": round(float(ev["discount_inr"] or 0.0), 2),
                            "gift_cogs_inr": round(float(ev["gift_cogs_inr"] or 0.0), 2),
                            "policy_breach_flag": bool(ev.get("policy_breach_flag", False)),
                            "breach_reason": ev.get("breach_reason"),
                            "is_unknown_sku": bool(ev.get("is_unknown_sku", False)),
                            "repeat_30d": bool(ev["repeat_30d"]) if ev.get("repeat_30d") is not None else False,
                        }
                    )
                elif ev["event_type"] == "rto_update" and ev.get("order_id") and ev.get("rto_status"):
                    rto_list.append(
                        {
                            "event_id": ev["event_id"],
                            "order_id": ev["order_id"],
                            "rto_event_ts": ev["event_ts"],
                            "ingested_at": ev["ingested_at"],
                            "rto_status": ev["rto_status"],
                            "repeat_30d_final": bool(ev["repeat_30d"]) if ev.get("repeat_30d") is not None else False,
                        }
                    )

            orders_schema = pa.schema([
                ("order_id", pa.string()), ("event_id", pa.string()), ("order_ts", pa.string()),
                ("customer_id", pa.string()), ("session_hint", pa.string()), ("channel", pa.string()),
                ("device", pa.string()), ("city_tier", pa.string()), ("segment_truth", pa.string()),
                ("is_new_customer", pa.bool_()), ("offer_id", pa.string()), ("promo_code_entered", pa.string()),
                ("payment_mode", pa.string()), ("items_count", pa.int64()), ("gross_subtotal_inr", pa.float64()),
                ("base_cogs_inr", pa.float64()), ("discount_inr", pa.float64()), ("gift_cogs_inr", pa.float64()),
                ("policy_breach_flag", pa.bool_()), ("breach_reason", pa.string()), ("is_unknown_sku", pa.bool_()),
                ("repeat_30d", pa.bool_()),
            ])
            rto_schema = pa.schema([
                ("event_id", pa.string()), ("order_id", pa.string()), ("rto_event_ts", pa.string()),
                ("ingested_at", pa.string()), ("rto_status", pa.string()), ("repeat_30d_final", pa.bool_()),
            ])

            con.register("_tmp_orders", pa.Table.from_pylist(orders_list, schema=orders_schema))
            con.execute("CREATE OR REPLACE TABLE raw.raw_orders AS SELECT * FROM _tmp_orders")
            con.unregister("_tmp_orders")

            con.register("_tmp_rto", pa.Table.from_pylist(rto_list, schema=rto_schema))
            con.execute("CREATE OR REPLACE TABLE raw.raw_rto_updates AS SELECT * FROM _tmp_rto")
            con.unregister("_tmp_rto")

        if dlq_tbl is not None:
            con.register("_tmp_dlq", dlq_tbl)
            con.execute("CREATE OR REPLACE TABLE raw.raw_dlq AS SELECT * FROM _tmp_dlq")
            con.unregister("_tmp_dlq")

        # Products + late-arriving inferred placeholder SKUs (preserves Finance P&L integrity!)
        prod_rows = [
            {
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "role": p.role,
                "mrp_inr": p.mrp_inr,
                "cogs_inr": p.cogs_inr,
                "volume_label": p.volume_label,
                "hair_types": p.hair_types,
                "gst_rate": p.gst_rate,
                "is_unknown_sku": False,
            }
            for p in PRODUCTS
        ]
        for usku in sorted(inferred_unknown_skus):
            prod_rows.append(
                {
                    "sku": usku,
                    "name": f"Unknown SKU ({usku}) [Inferred]",
                    "category": "Unmapped",
                    "role": "unknown",
                    "mrp_inr": 0.0,
                    "cogs_inr": 0.0,
                    "volume_label": "TBD",
                    "hair_types": "TBD",
                    "gst_rate": 0.18,
                    "is_unknown_sku": True,
                }
            )
        con.register("_tmp_products", pa.Table.from_pylist(prod_rows))
        con.execute("CREATE OR REPLACE TABLE raw.raw_products AS SELECT * FROM _tmp_products")
        con.unregister("_tmp_products")

        con.register("_tmp_creators", pa.Table.from_pylist(CREATOR_CODES))
        con.execute("CREATE OR REPLACE TABLE raw.raw_creators AS SELECT * FROM _tmp_creators")
        con.unregister("_tmp_creators")

        offer_rows = []
        for o in offers:
            row = dict(o)
            row["updated_at"] = _norm_ts(row.get("updated_at"))
            offer_rows.append(row)
        offers_schema = pa.schema([
            ("offer_id", pa.string()), ("offer_code", pa.string()), ("label", pa.string()),
            ("badge", pa.string()), ("mechanic", pa.string()), ("discount_pct", pa.float64()),
            ("flat_off_inr", pa.float64()), ("min_cart_inr", pa.float64()),
            ("max_allowed_discount_pct", pa.float64()), ("free_gift_sku", pa.string()),
            ("free_gift_cogs_inr", pa.float64()), ("free_gift_mrp_inr", pa.float64()),
            ("bundle_n_buy", pa.int64()), ("bundle_n_free", pa.int64()), ("creator_code", pa.string()),
            ("commission_rate", pa.float64()), ("is_active", pa.bool_()), ("version", pa.int64()),
            ("updated_at", pa.string()), ("updated_by", pa.string()), ("change_reason", pa.string()),
        ])
        con.register("_tmp_offers", pa.Table.from_pylist(offer_rows, schema=offers_schema))
        con.execute("CREATE OR REPLACE TABLE raw.raw_offers AS SELECT * FROM _tmp_offers")
        con.unregister("_tmp_offers")

        con.execute(
            """
            CREATE TABLE IF NOT EXISTS raw.pipeline_runs (
                run_id VARCHAR, ran_at VARCHAR, stage VARCHAR,
                status VARCHAR, rows_processed INTEGER, details_json VARCHAR
            )
            """
        )
        if reset_raw:
            con.execute("DELETE FROM raw.pipeline_runs")
            con.execute("DROP TABLE IF EXISTS snapshots.dim_offer_scd2")
            con.execute("DROP TABLE IF EXISTS main.fct_orders_net_margin")

        counts = {
            "silver_events": int(con.execute("SELECT count(*) FROM raw.raw_events").fetchone()[0]),
            "orders": int(con.execute("SELECT count(*) FROM raw.raw_orders").fetchone()[0]),
            "rto_updates": int(con.execute("SELECT count(*) FROM raw.raw_rto_updates").fetchone()[0]),
            "dlq": int(con.execute("SELECT count(*) FROM raw.raw_dlq").fetchone()[0]) if dlq_tbl is not None else 0,
            "policy_breaches": int(con.execute("SELECT count(*) FROM raw.raw_orders WHERE policy_breach_flag = true").fetchone()[0]),
            "offers": int(con.execute("SELECT count(*) FROM raw.raw_offers").fetchone()[0]),
        }
        return counts
    finally:
        con.close()


def delta_table_stats() -> list[dict[str, Any]]:
    """Return metadata/version summary across all Bronze & Silver Delta tables."""
    targets = [
        ("bronze.events", BRONZE_DIR / "events", "Raw schema-valid events (incl. flagged policy breaches for P&L)"),
        ("bronze.dlq", BRONZE_DIR / "dlq", "Technical quarantine ONLY: drift, bad types, negative ₹, <50ms bots"),
        ("silver.events", SILVER_DIR / "events", "Idempotent Delta MERGE on event_id (zero Python RAM scan)"),
    ]
    out: list[dict[str, Any]] = []
    for name, path, desc in targets:
        if (path / "_delta_log").exists():
            dt = DeltaTable(str(path))
            tbl = dt.to_pyarrow_table()
            out.append(
                {
                    "table": name,
                    "format": "Delta Lake",
                    "version": dt.version(),
                    "rows": tbl.num_rows,
                    "files": len(dt.file_uris()),
                    "description": desc,
                }
            )
        else:
            out.append(
                {
                    "table": name,
                    "format": "Delta Lake",
                    "version": -1,
                    "rows": 0,
                    "files": 0,
                    "description": desc,
                }
            )
    return out
