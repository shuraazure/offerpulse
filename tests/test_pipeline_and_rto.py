"""End-to-end Delta Lake dedup, late-arriving RTO, SCD2, and dbt quality-gate tests."""

from __future__ import annotations

import os
from pathlib import Path

from offerpulse import config
from offerpulse.catalog import default_offers
from offerpulse.dbt_runner import run_full_dbt_build
from offerpulse.pipeline import process_raw_batch, sync_delta_to_duckdb
from offerpulse.simulator import generate_batch_events


def test_pipeline_dedup_dlq_and_dbt_build(tmp_path: Path, monkeypatch):
    # Redirect lakehouse & DuckDB paths into isolated tmp directory
    data_dir = tmp_path / "data"
    lake = data_dir / "lakehouse"
    monkeypatch.setattr(config, "DATA_DIR", data_dir)
    monkeypatch.setattr(config, "LAKEHOUSE_DIR", lake)
    monkeypatch.setattr(config, "BRONZE_DIR", lake / "bronze")
    monkeypatch.setattr(config, "SILVER_DIR", lake / "silver")
    monkeypatch.setattr(config, "DUCKDB_PATH", data_dir / "test.duckdb")
    monkeypatch.setattr(config, "DBT_PROFILES_DIR", data_dir / "dbt_profiles")

    # Also patch imported module-level bindings
    import offerpulse.dbt_runner as dr
    import offerpulse.pipeline as pl

    monkeypatch.setattr(pl, "BRONZE_DIR", lake / "bronze")
    monkeypatch.setattr(pl, "SILVER_DIR", lake / "silver")
    monkeypatch.setattr(pl, "DUCKDB_PATH", data_dir / "test.duckdb")
    monkeypatch.setattr(dr, "DBT_PROFILES_DIR", data_dir / "dbt_profiles")
    monkeypatch.setattr(dr, "DUCKDB_PATH", data_dir / "test.duckdb")
    os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

    offers = default_offers()
    raw = generate_batch_events(n_sessions=220, offers=offers, seed=123, inject_chaos_rate=0.05)

    # First load
    r1 = process_raw_batch(raw, batch_id="t1", mode="overwrite")
    assert r1["accepted_to_bronze"] > 0
    assert r1["quarantined_to_dlq"] >= 1
    assert r1["delta_versions"]["silver_events"] == 0

    # Re-ingesting the EXACT same batch must drop 100% of clean events as duplicates!
    r2 = process_raw_batch(raw, batch_id="t2_replay", mode="append")
    assert r2["promoted_to_silver"] == 0
    assert r2["duplicates_dropped"] == r1["accepted_to_bronze"]

    counts = sync_delta_to_duckdb(offers, duckdb_path=data_dir / "test.duckdb", reset_raw=True)
    assert counts["orders"] > 0
    assert counts["rto_updates"] > 0

    dbt_res = run_full_dbt_build(duckdb_path=data_dir / "test.duckdb")
    assert dbt_res["ok"], f"dbt build failed: {dbt_res}"
    assert dbt_res["tests_summary"]["failed"] == 0
    assert dbt_res["tests_summary"]["passed"] >= 10
