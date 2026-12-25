"""Read-only live tracer: proves every UI action lands in Delta Lake -> DuckDB -> dbt Gold."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
from deltalake import DeltaTable

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LAKE = DATA_DIR / "lakehouse"
DB_PATH = DATA_DIR / "offerpulse.duckdb"


def _delta_info(label: str, path: Path) -> None:
    if not (path / "_delta_log").exists():
        print(f"  {label}: (not initialized)")
        return
    dt = DeltaTable(str(path))
    ver = dt.version()
    rows = dt.to_pyarrow_table().num_rows
    log_file = path / "_delta_log" / f"{ver:020d}.json"
    print(f"  {label:<14} v{ver:<3} | {rows:>6} rows | latest log: {log_file.name}")


def main() -> None:
    print("\n=== 1. DELTA LAKE (_delta_log/) ===")
    _delta_info("bronze.events", LAKE / "bronze" / "events")
    _delta_info("bronze.dlq", LAKE / "bronze" / "dlq")
    _delta_info("silver.events", LAKE / "silver" / "events")

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        print("\n=== 2. LATEST 3 RAW EVENTS (raw.raw_events) ===")
        for r in con.execute(
            """
            SELECT event_id, event_type, offer_id, dwell_ms, from_offer_id, order_id, policy_breach_flag, batch_id
            FROM raw.raw_events
            ORDER BY ingested_at DESC, event_ts DESC
            LIMIT 3
            """
        ).fetchall():
            print(" ", r)

        print("\n=== 3. LATEST 2 SESSIONS (main.fct_sessions) ===")
        for r in con.execute(
            """
            SELECT session_id, offer_id, round(total_offer_dwell_sec, 2) AS dwell_s,
                   offer_toggle_count AS toggles, hesitation_bucket, converted, order_id
            FROM main.fct_sessions
            ORDER BY session_start_ts DESC
            LIMIT 2
            """
        ).fetchall():
            print(" ", r)

        print("\n=== 4. LATEST 2 ORDERS (main.fct_orders_net_margin) ===")
        for r in con.execute(
            """
            SELECT order_id, offer_id, payment_mode, round(net_paid_inr, 2) AS net_paid,
                   round(gst_liability_inr, 2) AS gst, rto_status,
                   round(net_contribution_margin_inr, 2) AS margin, policy_breach_flag
            FROM main.fct_orders_net_margin
            ORDER BY order_ts DESC
            LIMIT 2
            """
        ).fetchall():
            print(" ", r)

        print("\n=== 5. LATEST 2 POLICY ANOMALIES (main.mart_ops_anomalies — KEPT IN P&L) ===")
        anomalies = con.execute(
            """
            SELECT order_id, offer_id, round(effective_discount_pct * 100, 1) AS disc_pct,
                   round(net_contribution_margin_inr, 2) AS margin, breach_reason
            FROM main.mart_ops_anomalies
            ORDER BY order_ts DESC
            LIMIT 2
            """
        ).fetchall()
        print("  (none)" if not anomalies else "\n".join(f"  {r}" for r in anomalies))

        print("\n=== 6. LATEST 2 TECHNICAL DLQ ROWS (raw.raw_dlq — QUARANTINED) ===")
        dlq = con.execute(
            """
            SELECT dlq_id, reason_code, error_detail, quarantined_at
            FROM raw.raw_dlq
            ORDER BY quarantined_at DESC
            LIMIT 2
            """
        ).fetchall()
        print("  (none)" if not dlq else "\n".join(f"  {r}" for r in dlq))

        print("\n=== 7. ACTIVE SCD2 VERSIONS (snapshots.dim_offer_scd2) ===")
        for r in con.execute(
            """
            SELECT offer_id, version, round(discount_pct * 100, 1) AS pct,
                   round(min_cart_inr, 0) AS min_cart, dbt_valid_from, dbt_valid_to
            FROM snapshots.dim_offer_scd2
            ORDER BY offer_id, version DESC
            LIMIT 8
            """
        ).fetchall():
            print(" ", r)

        print("\n=== 8. LATEST PIPELINE RUN (raw.pipeline_runs) ===")
        for r in con.execute(
            """
            SELECT run_id, stage, status, rows_processed, details_json
            FROM raw.pipeline_runs
            ORDER BY ran_at DESC
            LIMIT 2
            """
        ).fetchall():
            details = json.loads(r[4]) if r[4] else {}
            print(f"  {r[0]} | {r[1]} | {r[2]} | rows={r[3]} | {details}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
