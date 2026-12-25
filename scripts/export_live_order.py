"""Export the latest live browser/chaos batch from DuckDB to JSONL for ADF & Databricks upload,
and print current verified proof baselines for dbt and Apache Airflow.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    # 1. dbt run_results.json proof
    rr_path = ROOT / "dbt_offerpulse" / "target" / "run_results.json"
    if rr_path.exists():
        rr = json.loads(rr_path.read_text(encoding="utf-8"))
        results = rr.get("results", [])
        tests = [r for r in results if r.get("unique_id", "").startswith("test.")]
        passed = sum(1 for r in tests if r.get("status") == "pass")
        print(
            f"[dbt] target={rr.get('args', {}).get('target')} | "
            f"generated_at={rr.get('metadata', {}).get('generated_at')} | "
            f"elapsed={round(rr.get('elapsed_time', 0.0), 2)}s | "
            f"tests={passed}/{len(tests)} PASS"
        )

    # 2. Apache Airflow isolated DB proof
    af_db = ROOT / "data_airflow" / "offerpulse.duckdb"
    if af_db.exists():
        try:
            acon = duckdb.connect(str(af_db), read_only=True)
            try:
                ev_n = acon.execute("SELECT count(*) FROM raw.raw_events").fetchone()[0]
                ord_n = acon.execute("SELECT count(*) FROM main.fct_orders_net_margin").fetchone()[0]
                runs = acon.execute(
                    "SELECT count(DISTINCT batch_id) FROM raw.raw_events"
                ).fetchone()[0]
                print(f"[airflow] batches={runs} | raw_events={ev_n} | orders={ord_n}")
            finally:
                acon.close()
        except duckdb.IOException:
            print("[airflow] DB written by newer DuckDB inside Docker — query via: docker exec moxie-airflow-scheduler-1 ...")
    else:
        print("[airflow] data_airflow/offerpulse.duckdb not initialized yet")

    # 3. Export latest live non-seed batch (user's Storefront Lab click!)
    db_path = ROOT / "data" / "offerpulse.duckdb"
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        batch = con.execute(
            "SELECT batch_id FROM raw.raw_events "
            "WHERE batch_id != 'seed_initial' "
            "ORDER BY ingested_at DESC LIMIT 1"
        ).fetchone()
        if not batch:
            print("[export] No live non-seed batch found yet — place an order in Storefront Lab first.")
            return
        bid = batch[0]
        cur = con.execute("SELECT * FROM raw.raw_events WHERE batch_id = ?", [bid])
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        out_path = ROOT / "data" / "my_live_order.jsonl"
        order_ids: set[str] = set()
        with out_path.open("w", encoding="utf-8") as f:
            for r in rows:
                rec = dict(zip(cols, r, strict=False))
                if rec.get("items_json"):
                    rec["items"] = json.loads(rec.pop("items_json"))
                else:
                    rec.pop("items_json", None)
                if rec.get("order_id"):
                    order_ids.add(rec["order_id"])
                f.write(json.dumps(rec, default=str) + "\n")
        print(
            f"[export] batch_id={bid} | rows={len(rows)} | "
            f"orders={sorted(order_ids)} -> {out_path}"
        )
    finally:
        con.close()


if __name__ == "__main__":
    main()
