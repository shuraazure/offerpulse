"""Apache Airflow end-to-end orchestration DAG for OfferPulse.

Flow:
  wait_for_landing_batch (Sensor)
    -> ingest_contract_and_dlq (Bronze Delta + Quarantine DLQ)
    -> sync_silver_to_warehouse (Idempotent dedup + DuckDB/Databricks staging)
    -> dlq_spike_guardrail (Short-circuit alert if DLQ rate > 15%)
    -> dbt_group (dbt snapshot [SCD2] -> dbt run [Star Schema] -> dbt test [Quality Gate])
    -> refresh_thompson_bandit (Update optimal net-margin offer router policy)
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.sensors.filesystem import FileSensor
from airflow.utils.task_group import TaskGroup

from airflow import DAG

logger = logging.getLogger("offerpulse.airflow")

PROJECT_ROOT = Path(os.getenv("OFFERPULSE_HOME", "/opt/airflow/offerpulse"))
DATA_DIR = Path(os.getenv("OFFERPULSE_DATA_DIR", str(PROJECT_ROOT / "data")))
DBT_DIR = PROJECT_ROOT / "dbt_offerpulse"
DBT_PROFILES_DIR = DATA_DIR / "dbt_profiles"
DBT_TARGET_DIR = DATA_DIR / "dbt_target"
LANDING_GLOB = os.getenv("OFFERPULSE_LANDING_PATH", str(PROJECT_ROOT / "data" / "landing"))
DLQ_RATE_MAX = float(os.getenv("OFFERPULSE_DLQ_RATE_MAX", "0.15"))


def _on_failure_alert(context: dict) -> None:
    ti = context.get("task_instance")
    dag_id = ti.dag_id if ti else "offerpulse_e2e_dag"
    task_id = ti.task_id if ti else "unknown"
    exc = context.get("exception")
    # Hook Slack/PagerDuty webhook here in production
    logger.error("ALERT [%s.%s] failed on ds=%s: %s", dag_id, task_id, context.get("ds"), exc)


def _ingest_and_quarantine(**context) -> dict:
    from offerpulse.catalog import default_offers
    from offerpulse.dbt_runner import write_duckdb_profile
    from offerpulse.pipeline import process_raw_batch, sync_delta_to_duckdb
    from offerpulse.simulator import generate_batch_events

    run_id = context["run_id"]
    raw_events = generate_batch_events(
        n_sessions=300,
        offers=default_offers(),
        span_hours=240.0,
        inject_chaos_rate=0.04,
    )
    batch = process_raw_batch(raw_events, batch_id=f"af_{run_id[:16]}", mode="append")
    sync_delta_to_duckdb(default_offers())
    write_duckdb_profile()
    context["ti"].xcom_push(key="batch_stats", value=batch)
    return batch


def _check_dlq_spike(**context) -> None:
    stats = context["ti"].xcom_pull(task_ids="ingest_contract_and_dlq", key="batch_stats") or {}
    received = max(int(stats.get("received", 1)), 1)
    quarantined = int(stats.get("quarantined_to_dlq", 0))
    rate = quarantined / received
    logger.info("DLQ rate=%.2f%% (%d/%d)", rate * 100.0, quarantined, received)
    if rate > DLQ_RATE_MAX:
        raise ValueError(
            f"DLQ spike breached guardrail: {rate:.1%} > {DLQ_RATE_MAX:.1%} "
            f"(possible broken promo deploy or bot scrape!)"
        )


def _refresh_bandit_policy() -> dict:
    import duckdb

    from offerpulse.bandit import compute_thompson_allocation
    from offerpulse.catalog import default_offers
    from offerpulse.config import DUCKDB_PATH

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        cur = con.execute("SELECT * FROM main.mart_offer_elasticity")
        cols = [d[0] for d in cur.description]
        oracle_rows = [dict(zip(cols, r, strict=False)) for r in cur.fetchall()]

        ctx_cur = con.execute("SELECT * FROM main.mart_contextual_bandit_stats")
        ctx_cols = [d[0] for d in ctx_cur.description]
        contextual_rows = [dict(zip(ctx_cols, r, strict=False)) for r in ctx_cur.fetchall()]
    finally:
        con.close()

    res = compute_thompson_allocation(
        oracle_rows,
        default_offers(),
        contextual_rows=contextual_rows,
    )
    logger.info(
        "Bandit refreshed: oracle recovery=%s/%s | contextual buckets=%s",
        res["ground_truth_recovery"]["exact_matches"],
        res["ground_truth_recovery"]["total_segments"],
        len(res["contextual_buckets"]),
    )
    return res["ground_truth_recovery"]


default_args = {
    "owner": "data-eng",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "on_failure_callback": _on_failure_alert,
}

with DAG(
    dag_id="offerpulse_e2e_dag",
    description="End-to-end D2C discount elasticity pipeline: Bronze Delta -> DLQ gate -> dbt SCD2/Gold -> Bandit refresh",
    start_date=datetime(2026, 12, 10),
    schedule="@hourly",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["offerpulse", "marketing-eng", "dbt", "delta-lake"],
) as dag:
    wait_for_landing = FileSensor(
        task_id="wait_for_landing_batch",
        filepath=LANDING_GLOB,
        poke_interval=30,
        timeout=300,
        mode="reschedule",
        soft_fail=True,
    )

    ingest_task = PythonOperator(
        task_id="ingest_contract_and_dlq",
        python_callable=_ingest_and_quarantine,
    )

    dlq_gate = PythonOperator(
        task_id="dlq_spike_guardrail",
        python_callable=_check_dlq_spike,
    )

    dbt_flags = (
        f"--profiles-dir {DBT_PROFILES_DIR} "
        f"--target-path {DBT_TARGET_DIR} "
        "--target ${DBT_TARGET:-duckdb}"
    )
    with TaskGroup(group_id="dbt_quality_gated_marts") as dbt_group:
        dbt_snapshot = BashOperator(
            task_id="dbt_snapshot_scd2",
            bash_command=f"cd {DBT_DIR} && dbt snapshot {dbt_flags}",
        )
        dbt_run = BashOperator(
            task_id="dbt_run_star_schema",
            bash_command=f"cd {DBT_DIR} && dbt run {dbt_flags}",
        )
        dbt_test = BashOperator(
            task_id="dbt_test_hard_gate",
            bash_command=f"cd {DBT_DIR} && dbt test {dbt_flags}",
        )
        dbt_snapshot >> dbt_run >> dbt_test

    refresh_bandit = PythonOperator(
        task_id="refresh_thompson_bandit",
        python_callable=_refresh_bandit_policy,
    )

    wait_for_landing >> ingest_task >> dlq_gate >> dbt_group >> refresh_bandit
