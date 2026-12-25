"""Thread-safe state manager coordinating Delta Lake, DuckDB, dbt, and the live bandit."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import duckdb

from offerpulse.bandit import compute_thompson_allocation
from offerpulse.catalog import (
    CREATOR_CODES,
    PRODUCT_BY_SKU,
    compute_offer_discount,
    default_offers,
    utc_now_iso,
)
from offerpulse.cloud_sync import push_events_to_cloud
from offerpulse.config import (
    DATA_DISCLAIMER,
    DEFAULT_RANDOM_SEED,
    DEFAULT_SEED_SESSIONS,
    DUCKDB_PATH,
    ensure_dirs,
)
from offerpulse.dbt_runner import parse_dbt_artifacts, run_full_dbt_build
from offerpulse.pipeline import delta_table_stats, process_raw_batch, sync_delta_to_duckdb
from offerpulse.simulator import generate_batch_events, sample_offer_preview_skus


class OfferPulseStore:
    """Single source of truth for the running FastAPI service & CLI bootstrapper."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.offers: list[dict[str, Any]] = default_offers()
        self.last_dbt_result: dict[str, Any] | None = None
        self.last_bandit: dict[str, Any] | None = None
        self.bootstrapped = False

    def _offers_file(self):
        ensure_dirs()
        return DUCKDB_PATH.parent / "offers_state.json"

    def _save_offers(self) -> None:
        self._offers_file().write_text(json.dumps(self.offers, indent=2), encoding="utf-8")

    def _load_offers(self) -> None:
        f = self._offers_file()
        if f.exists():
            self.offers = json.loads(f.read_text(encoding="utf-8"))
        else:
            self.offers = default_offers()
            self._save_offers()

    def _record_run(self, stage: str, status: str, rows: int, details: dict[str, Any]) -> None:
        con = duckdb.connect(str(DUCKDB_PATH))
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS raw.pipeline_runs (
                    run_id VARCHAR, ran_at VARCHAR, stage VARCHAR,
                    status VARCHAR, rows_processed INTEGER, details_json VARCHAR
                )
                """
            )
            con.execute(
                "INSERT INTO raw.pipeline_runs VALUES (?, ?, ?, ?, ?, ?)",
                [
                    f"run_{uuid.uuid4().hex[:8]}",
                    utc_now_iso(),
                    stage,
                    status,
                    int(rows),
                    json.dumps(details),
                ],
            )
        finally:
            con.close()

    def bootstrap(self, force_reset: bool = False, n_sessions: int = DEFAULT_SEED_SESSIONS) -> dict[str, Any]:
        with self._lock:
            ensure_dirs()
            has_db = DUCKDB_PATH.exists()
            has_gold = False
            if has_db and not force_reset:
                con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
                try:
                    t = con.execute(
                        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'mart_offer_elasticity'"
                    ).fetchone()[0]
                    has_gold = t > 0
                finally:
                    con.close()

            if force_reset or not has_gold:
                self.offers = default_offers()
                self._save_offers()
                raw = generate_batch_events(
                    n_sessions=n_sessions,
                    offers=self.offers,
                    span_hours=240.0,
                    seed=DEFAULT_RANDOM_SEED,
                    inject_chaos_rate=0.04,
                )
                batch_info = process_raw_batch(raw, batch_id="seed_initial", mode="overwrite")
                counts = sync_delta_to_duckdb(self.offers, reset_raw=True)
                self._record_run("seed_ingest", "ok", batch_info["promoted_to_silver"], batch_info)
                dbt_res = run_full_dbt_build()
                self.last_dbt_result = dbt_res
                self._record_run(
                    "dbt_build",
                    "ok" if dbt_res["ok"] else "failed",
                    counts["orders"],
                    dbt_res["tests_summary"],
                )
                if not dbt_res["ok"]:
                    raise RuntimeError(f"dbt build failed: {dbt_res}")
            else:
                self._load_offers()
                if self.last_dbt_result is None:
                    self.last_dbt_result = {
                        "ok": True,
                        "tests_summary": parse_dbt_artifacts()["tests_summary"],
                        "ran_at": utc_now_iso(),
                    }

            self.refresh_bandit()
            self.bootstrapped = True
            return self.get_overview()

    def _query_all(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        from decimal import Decimal

        con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
        try:
            cur = con.execute(sql, params or [])
            cols = [d[0] for d in cur.description]
            out: list[dict[str, Any]] = []
            for row in cur.fetchall():
                cleaned = [float(v) if isinstance(v, Decimal) else v for v in row]
                out.append(dict(zip(cols, cleaned, strict=False)))
            return out
        finally:
            con.close()

    def refresh_bandit(self) -> dict[str, Any]:
        oracle_rows = self._query_all("SELECT * FROM main.mart_offer_elasticity")
        contextual_rows = self._query_all("SELECT * FROM main.mart_contextual_bandit_stats")
        self.last_bandit = compute_thompson_allocation(
            oracle_rows, self.offers, contextual_rows=contextual_rows
        )
        return self.last_bandit

    def get_catalog(self) -> dict[str, Any]:
        return {
            "products": sample_offer_preview_skus(),
            "offers": self.offers,
            "creators": CREATOR_CODES,
            "disclaimer": DATA_DISCLAIMER,
        }

    def get_overview(self) -> dict[str, Any]:
        kpis = self._query_all(
            """
            SELECT
                count(*) AS total_sessions,
                count(*) FILTER (WHERE converted) AS converted_sessions,
                round(100.0 * avg(CASE WHEN converted THEN 1.0 ELSE 0.0 END), 2) AS overall_cvr_pct,
                count(*) FILTER (WHERE is_coupon_hunter) AS coupon_hunter_sessions,
                round(avg(failed_coupon_attempts), 2) AS avg_failed_coupons
            FROM main.fct_sessions
            """
        )[0]
        fin = self._query_all(
            """
            SELECT
                count(*) AS total_orders,
                round(sum(gross_subtotal_inr), 0) AS gross_rev_inr,
                round(sum(discount_inr), 0) AS total_discount_inr,
                round(sum(net_paid_inr), 0) AS net_paid_inr,
                round(sum(gst_liability_inr), 0) AS total_gst_inr,
                round(sum(net_contribution_margin_inr), 0) AS net_margin_inr,
                round(sum(rto_loss_inr), 0) AS total_rto_loss_inr,
                round(100.0 * avg(CASE WHEN is_rto THEN 1.0 ELSE 0.0 END), 2) AS rto_rate_pct,
                round(100.0 * avg(CASE WHEN payment_mode = 'cod' THEN 1.0 ELSE 0.0 END), 2) AS cod_share_pct,
                round(100.0 * avg(CASE WHEN repeat_30d_final THEN 1.0 ELSE 0.0 END), 2) AS repeat_30d_pct,
                round(sum(CASE WHEN is_oracle_bleed_risk THEN discount_inr ELSE 0 END), 0) AS bleed_discount_inr,
                count(*) FILTER (WHERE policy_breach_flag = true) AS policy_breach_orders,
                count(*) FILTER (WHERE is_reward_mature = false) AS immature_pending_orders,
                round(avg(gross_subtotal_inr), 0) AS avg_order_value_inr
            FROM main.fct_orders_net_margin
            """
        )[0]
        by_offer = self._query_all(
            """
            SELECT
                offer_id,
                max(offer_label) AS offer_label,
                max(offer_badge) AS offer_badge,
                max(mechanic) AS mechanic,
                sum(impressions) AS impressions,
                sum(orders) AS orders,
                round(100.0 * sum(orders) / nullif(sum(impressions), 0), 2) AS cvr_pct,
                round(sum(net_margin_total_inr) / nullif(sum(impressions), 0), 2) AS margin_per_imp_inr,
                round(sum(net_margin_total_inr), 0) AS net_margin_total_inr,
                round(sum(gross_rev_total_inr), 0) AS gross_rev_total_inr,
                round(sum(discount_total_inr), 0) AS discount_total_inr,
                round(sum(gift_cogs_total_inr), 0) AS gift_cogs_total_inr,
                round(sum(rto_loss_total_inr), 0) AS rto_loss_total_inr,
                round(sum(commission_total_inr), 0) AS commission_total_inr,
                round(100.0 * sum(rto_orders) / nullif(sum(orders), 0), 2) AS rto_rate_pct,
                round(100.0 * sum(cod_orders) / nullif(sum(orders), 0), 2) AS cod_share_pct,
                round(100.0 * sum(repeat_30d_orders) / nullif(sum(orders), 0), 2) AS repeat_30d_pct,
                round(sum(discount_total_inr) / nullif(sum(gross_rev_total_inr), 0) * 100, 1) AS effective_discount_pct,
                round(avg(uplift_margin_vs_ctrl_inr), 2) AS avg_uplift_vs_ctrl_inr
            FROM main.mart_offer_elasticity
            GROUP BY offer_id
            ORDER BY margin_per_imp_inr DESC
            """
        )
        segment_matrix = self._query_all(
            """
            SELECT
                segment_truth,
                offer_id,
                impressions,
                orders,
                round(cvr * 100.0, 1) AS cvr_pct,
                round(margin_per_imp_inr, 2) AS margin_per_imp_inr,
                round(uplift_margin_vs_ctrl_inr, 2) AS uplift_margin_vs_ctrl_inr,
                round(rto_rate * 100.0, 1) AS rto_rate_pct,
                round(repeat_30d_rate * 100.0, 1) AS repeat_30d_pct,
                round(discount_total_inr, 0) AS discount_total_inr,
                round(bleed_risk_share * 100.0, 1) AS bleed_risk_pct
            FROM main.mart_offer_elasticity
            ORDER BY segment_truth, margin_per_imp_inr DESC
            """
        )
        waterfall = self._query_all(
            """
            SELECT
                offer_id,
                max(offer_badge) AS offer_badge,
                count(*) AS orders,
                round(avg(gross_subtotal_inr), 2) AS avg_gross_inr,
                round(avg(discount_inr), 2) AS avg_discount_inr,
                round(avg(customer_shipping_rev_inr), 2) AS avg_ship_rev_inr,
                round(avg(gst_liability_inr), 2) AS avg_gst_inr,
                round(avg(base_cogs_inr), 2) AS avg_cogs_inr,
                round(avg(gift_cogs_inr), 2) AS avg_gift_cogs_inr,
                round(avg(fulfillment_and_fee_inr), 2) AS avg_fees_inr,
                round(avg(creator_commission_inr), 2) AS avg_commission_inr,
                round(avg(rto_loss_inr), 2) AS avg_rto_loss_inr,
                round(avg(net_contribution_margin_inr), 2) AS avg_net_margin_inr,
                round(avg(pre_rto_margin_inr), 2) AS avg_pre_rto_margin_inr,
                round(avg(rto_lag_hours), 1) AS avg_rto_lag_hours
            FROM main.fct_orders_net_margin
            GROUP BY offer_id
            ORDER BY avg_net_margin_inr DESC
            """
        )
        recon = self._query_all(
            """
            WITH cutoff AS (
                SELECT max(session_start_ts) - interval '120 hours' AS mature_cutoff_ts
                FROM main.fct_sessions
            )
            SELECT
                count(*) AS total_sessions,
                count(*) FILTER (WHERE s.session_start_ts > c.mature_cutoff_ts) AS immature_cohort_sessions,
                count(*) FILTER (WHERE s.session_start_ts <= c.mature_cutoff_ts AND coalesce(o.policy_breach_flag, false)) AS mature_breach_sessions,
                count(*) FILTER (WHERE s.session_start_ts <= c.mature_cutoff_ts AND NOT coalesce(o.policy_breach_flag, false) AND NOT coalesce(o.is_unknown_sku, false)) AS training_sessions,
                count(*) FILTER (WHERE s.converted) AS total_orders,
                count(*) FILTER (WHERE s.converted AND s.session_start_ts > c.mature_cutoff_ts) AS immature_cohort_orders,
                count(*) FILTER (WHERE s.converted AND s.session_start_ts <= c.mature_cutoff_ts AND coalesce(o.policy_breach_flag, false)) AS mature_breach_orders,
                count(*) FILTER (WHERE s.converted AND s.session_start_ts <= c.mature_cutoff_ts AND NOT coalesce(o.policy_breach_flag, false) AND NOT coalesce(o.is_unknown_sku, false)) AS training_orders
            FROM main.fct_sessions s
            LEFT JOIN main.fct_orders_net_margin o ON s.order_id = o.order_id
            CROSS JOIN cutoff c
            """
        )[0]
        dlq_count = self._query_all("SELECT count(*) AS cnt FROM raw.raw_dlq")[0]["cnt"]
        dbt_art = parse_dbt_artifacts()
        return {
            "disclaimer": DATA_DISCLAIMER,
            "kpis": {**kpis, **fin, "dlq_count": dlq_count},
            "reconciliation": recon,
            "by_offer": by_offer,
            "segment_matrix": segment_matrix,
            "waterfall": waterfall,
            "bandit": self.last_bandit,
            "tests_summary": dbt_art["tests_summary"],
            "delta_tables": delta_table_stats(),
            "offers": self.offers,
        }

    def get_watchdog(self) -> dict[str, Any]:
        dlq_rows = self._query_all(
            """
            SELECT dlq_id, event_id, reason_code, error_detail, raw_payload_json, quarantined_at, batch_id
            FROM raw.raw_dlq
            ORDER BY quarantined_at DESC
            LIMIT 60
            """
        )
        dlq_summary = self._query_all(
            """
            SELECT reason_code, count(*) AS count
            FROM raw.raw_dlq
            GROUP BY reason_code
            ORDER BY count DESC
            """
        )
        scd2_rows = self._query_all(
            """
            SELECT
                offer_id, offer_code, label, mechanic,
                round(discount_pct * 100, 1) AS discount_pct_display,
                flat_off_inr, min_cart_inr, free_gift_cogs_inr,
                commission_rate, version, updated_by, change_reason,
                cast(dbt_valid_from AS VARCHAR) AS valid_from,
                cast(dbt_valid_to AS VARCHAR) AS valid_to,
                (dbt_valid_to IS NULL) AS is_current
            FROM snapshots.dim_offer_scd2
            ORDER BY offer_id, dbt_valid_from DESC
            """
        )
        runs = self._query_all(
            """
            SELECT run_id, ran_at, stage, status, rows_processed, details_json
            FROM raw.pipeline_runs
            ORDER BY ran_at DESC
            LIMIT 25
            """
        )
        late_rto_samples = self._query_all(
            """
            SELECT
                order_id, offer_id, payment_mode, rto_status,
                round(rto_lag_hours, 1) AS rto_lag_hours,
                round(pre_rto_margin_inr, 0) AS pre_rto_margin_inr,
                round(net_contribution_margin_inr, 0) AS final_net_margin_inr,
                round(rto_loss_inr, 0) AS rto_loss_inr,
                cast(order_ts AS VARCHAR) AS order_ts
            FROM main.fct_orders_net_margin
            WHERE is_rto = true
            ORDER BY order_ts DESC
            LIMIT 15
            """
        )
        ops_anomalies = self._query_all(
            """
            SELECT
                order_id, offer_id, promo_code_entered, payment_mode,
                round(gross_subtotal_inr, 0) AS gross_subtotal_inr,
                round(discount_inr, 0) AS discount_inr,
                round(effective_discount_pct * 100, 1) AS effective_discount_pct_display,
                round(net_contribution_margin_inr, 0) AS net_contribution_margin_inr,
                breach_reason, is_unknown_sku, rto_status,
                cast(order_ts AS VARCHAR) AS order_ts
            FROM main.mart_ops_anomalies
            ORDER BY order_ts DESC
            LIMIT 40
            """
        )
        return {
            "delta_tables": delta_table_stats(),
            "dlq_summary": dlq_summary,
            "dlq_rows": dlq_rows,
            "ops_anomalies": ops_anomalies,
            "scd2_history": scd2_rows,
            "pipeline_runs": runs,
            "late_rto_samples": late_rto_samples,
            "offers": self.offers,
        }

    def get_timing(self) -> dict[str, Any]:
        summary = self._query_all(
            """
            SELECT
                count(*) AS tracked_sessions,
                round(quantile_cont(total_offer_dwell_sec, 0.5), 1) AS p50_hover_dwell_sec,
                round(quantile_cont(total_offer_dwell_sec, 0.9), 1) AS p90_hover_dwell_sec,
                round(quantile_cont(time_hover_to_atc_sec, 0.5), 1) AS p50_hover_to_atc_sec,
                round(quantile_cont(time_atc_to_checkout_sec, 0.5), 1) AS p50_atc_to_checkout_sec,
                round(quantile_cont(time_hover_to_order_sec, 0.5), 1) AS p50_hover_to_order_sec,
                round(quantile_cont(time_hover_to_order_sec, 0.9), 1) AS p90_hover_to_order_sec,
                sum(desktop_hover_events) AS desktop_hover_events,
                sum(mobile_dwell_events) AS mobile_dwell_events,
                round(avg(offer_toggle_count), 2) AS avg_toggles
            FROM main.fct_sessions
            WHERE offer_hover_count > 0
            """
        )[0]
        by_offer = self._query_all(
            """
            SELECT
                offer_id, offer_badge, offer_label, mechanic, converted, sessions,
                round(avg_hovers, 1) AS avg_hovers,
                round(avg_toggles, 2) AS avg_toggles,
                round(p50_hover_dwell_sec, 1) AS p50_hover_dwell_sec,
                round(p90_hover_dwell_sec, 1) AS p90_hover_dwell_sec,
                round(p50_to_first_hover_sec, 1) AS p50_to_first_hover_sec,
                round(p50_hover_to_atc_sec, 1) AS p50_hover_to_atc_sec,
                round(p90_hover_to_atc_sec, 1) AS p90_hover_to_atc_sec,
                round(p50_atc_to_checkout_sec, 1) AS p50_atc_to_checkout_sec,
                round(p90_atc_to_checkout_sec, 1) AS p90_atc_to_checkout_sec,
                round(p50_hover_to_order_sec, 1) AS p50_hover_to_order_sec,
                round(p90_hover_to_order_sec, 1) AS p90_hover_to_order_sec
            FROM main.mart_offer_timing
            ORDER BY offer_id, converted DESC
            """
        )
        by_segment = self._query_all(
            """
            SELECT
                s.segment_truth,
                count(*) AS sessions,
                round(100.0 * avg(CASE WHEN s.converted THEN 1.0 ELSE 0.0 END), 1) AS cvr_pct,
                round(quantile_cont(s.total_offer_dwell_sec, 0.5), 1) AS p50_hover_dwell_sec,
                round(quantile_cont(s.time_hover_to_atc_sec, 0.5), 1) AS p50_hover_to_atc_sec,
                round(quantile_cont(s.time_atc_to_checkout_sec, 0.5), 1) AS p50_atc_to_checkout_sec,
                round(quantile_cont(s.time_hover_to_order_sec, 0.5), 1) AS p50_hover_to_order_sec,
                round(avg(s.offer_toggle_count), 2) AS avg_toggles,
                round(100.0 * coalesce(sum(CASE WHEN o.is_rto THEN 1 ELSE 0 END), 0) / nullif(sum(CASE WHEN s.converted THEN 1 ELSE 0 END), 0), 1) AS rto_rate_pct
            FROM main.fct_sessions s
            LEFT JOIN main.fct_orders_net_margin o ON s.order_id = o.order_id
            WHERE s.offer_hover_count > 0
            GROUP BY s.segment_truth
            ORDER BY p50_hover_dwell_sec ASC
            """
        )
        by_hesitation = self._query_all(
            """
            SELECT
                s.hesitation_bucket,
                count(*) AS sessions,
                round(100.0 * avg(CASE WHEN s.converted THEN 1.0 ELSE 0.0 END), 1) AS cvr_pct,
                round(avg(s.offer_toggle_count), 2) AS avg_toggles,
                round(quantile_cont(s.time_hover_to_atc_sec, 0.5), 1) AS p50_hover_to_atc_sec,
                round(quantile_cont(s.time_hover_to_order_sec, 0.5), 1) AS p50_hover_to_order_sec,
                round(avg(coalesce(o.net_contribution_margin_inr, 0.0)), 1) AS margin_per_imp_inr,
                round(100.0 * coalesce(sum(CASE WHEN o.is_rto THEN 1 ELSE 0 END), 0) / nullif(sum(CASE WHEN s.converted THEN 1 ELSE 0 END), 0), 1) AS rto_rate_pct
            FROM main.fct_sessions s
            LEFT JOIN main.fct_orders_net_margin o ON s.order_id = o.order_id
            GROUP BY s.hesitation_bucket
            ORDER BY
                CASE s.hesitation_bucket
                    WHEN 'instant_lt3s' THEN 1
                    WHEN 'comparing_3_10s' THEN 2
                    WHEN 'hesitating_gt10s' THEN 3
                    ELSE 4
                END
            """
        )
        live_sessions = self._query_all(
            """
            SELECT
                session_id,
                offer_id,
                segment_truth,
                converted,
                offer_hover_count,
                offer_toggle_count,
                round(total_offer_dwell_sec, 2) AS total_offer_dwell_sec,
                round(time_hover_to_atc_sec, 1) AS time_hover_to_atc_sec,
                round(time_hover_to_order_sec, 1) AS time_hover_to_order_sec,
                hesitation_bucket,
                cast(session_end_ts AS VARCHAR) AS ended_at
            FROM main.fct_sessions
            WHERE source_system = 'storefront_lab'
            ORDER BY session_end_ts DESC
            LIMIT 12
            """
        )
        return {
            "summary": summary,
            "by_offer": by_offer,
            "by_segment": by_segment,
            "by_hesitation": by_hesitation,
            "live_sessions": live_sessions,
        }

    def get_lineage(self) -> dict[str, Any]:
        art = parse_dbt_artifacts()
        return {
            **art,
            "last_dbt_result": self.last_dbt_result,
        }

    def ingest_live_events(self, events: list[dict[str, Any]], rebuild_dbt: bool = True) -> dict[str, Any]:
        with self._lock:
            batch_info = process_raw_batch(events, mode="append")
            counts = sync_delta_to_duckdb(self.offers)
            self._record_run("live_ingest", "ok", batch_info["received"], batch_info)
            dbt_res = None
            if rebuild_dbt:
                dbt_res = run_full_dbt_build()
                self.last_dbt_result = dbt_res
                self._record_run(
                    "dbt_build",
                    "ok" if dbt_res["ok"] else "failed",
                    counts["orders"],
                    dbt_res["tests_summary"],
                )
                if not dbt_res["ok"]:
                    raise RuntimeError(f"dbt build failed: {dbt_res}")
                self.refresh_bandit()
            return {"batch": batch_info, "counts": counts, "dbt": dbt_res}

    def simulate_traffic(self, n_sessions: int = 250, use_bandit_policy: bool = True) -> dict[str, Any]:
        with self._lock:
            policy = self.last_bandit["policy_probs"] if (use_bandit_policy and self.last_bandit) else None
            raw = generate_batch_events(
                n_sessions=n_sessions,
                offers=self.offers,
                span_hours=12.0,
                seed=None,
                inject_chaos_rate=0.05,
                policy_probs=policy,
            )
            return self.ingest_live_events(raw, rebuild_dbt=True)

    def storefront_checkout(
        self,
        items: list[dict[str, Any]],
        offer_id: str,
        payment_mode: str,
        stacked_extra_pct: float = 0.0,
        simulate_late_rto: bool = False,
        customer_segment: str = "persuadable",
        timing_events: list[dict[str, Any]] | None = None,
        session_started_at: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            offer = next((o for o in self.offers if o["offer_id"] == offer_id), self.offers[0])
            enriched_items = [
                {"sku": it["sku"], "qty": int(it["qty"]), "unit_price_inr": PRODUCT_BY_SKU[it["sku"]].mrp_inr}
                for it in items
                if it["sku"] in PRODUCT_BY_SKU and int(it["qty"]) > 0
            ]
            if not enriched_items:
                raise ValueError("Cart must contain at least one valid SKU")
            calc = compute_offer_discount(offer, enriched_items, stacked_extra_pct=stacked_extra_pct)
            now = datetime.now(timezone.utc)
            try:
                t_start = datetime.fromisoformat(session_started_at.replace("Z", "+00:00")) if session_started_at else (now - timedelta(seconds=25))
                if t_start > now:
                    t_start = now - timedelta(seconds=20)
            except Exception:
                t_start = now - timedelta(seconds=25)
            cid = f"cust_demo_{uuid.uuid4().hex[:6]}"
            sh = f"sess_demo_{uuid.uuid4().hex[:6]}"
            oid = f"ORD-LIVE-{uuid.uuid4().hex[:6].upper()}"
            lead_sku = enriched_items[0]["sku"]
            events: list[dict[str, Any]] = [
                {
                    "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                    "event_ts": t_start.isoformat(),
                    "customer_id": cid, "session_hint": sh, "event_type": "page_view",
                    "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                    "segment_truth": customer_segment, "sku": lead_sku, "offer_id": offer_id,
                    "cart_value_inr": calc["gross_subtotal_inr"], "source_system": "storefront_lab",
                },
            ]
            # Append real browser hover/toggle/add_to_cart micro-interaction events
            saw_atc = False
            for idx, te in enumerate((timing_events or [])[:40]):
                et = te.get("event_type")
                if et not in ("offer_hover", "offer_toggle", "add_to_cart"):
                    continue
                if et == "add_to_cart":
                    saw_atc = True
                ev_ts = te.get("event_ts") or (t_start + timedelta(seconds=idx + 1)).isoformat()
                row: dict[str, Any] = {
                    "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                    "event_ts": ev_ts,
                    "customer_id": cid, "session_hint": sh, "event_type": et,
                    "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                    "segment_truth": customer_segment, "sku": te.get("sku") or lead_sku,
                    "offer_id": te.get("offer_id") or offer_id,
                    "cart_value_inr": calc["gross_subtotal_inr"],
                    "interaction_mode": "desktop_hover",
                    "source_system": "storefront_lab",
                }
                if et == "offer_hover":
                    row["dwell_ms"] = max(50, int(te.get("dwell_ms") or 50))
                    elem = te.get("hover_element") or "badge"
                    row["hover_element"] = elem if elem in ("badge", "coupon_drawer", "min_cart_bar", "pdp_price") else "badge"
                elif et == "offer_toggle":
                    row["from_offer_id"] = te.get("from_offer_id")
                events.append(row)

            if not saw_atc:
                events.append(
                    {
                        "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                        "event_ts": (now - timedelta(seconds=4)).isoformat(),
                        "customer_id": cid, "session_hint": sh, "event_type": "add_to_cart",
                        "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                        "segment_truth": customer_segment, "sku": lead_sku, "offer_id": offer_id,
                        "cart_value_inr": calc["gross_subtotal_inr"], "source_system": "storefront_lab",
                    }
                )
            events.append(
                {
                    "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                    "event_ts": (now - timedelta(seconds=1)).isoformat(),
                    "customer_id": cid, "session_hint": sh, "event_type": "checkout_start",
                    "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                    "segment_truth": customer_segment, "sku": lead_sku, "offer_id": offer_id,
                    "cart_value_inr": calc["gross_subtotal_inr"], "source_system": "storefront_lab",
                }
            )
            events.append(
                {
                    "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                    "event_ts": now.isoformat(),
                    "customer_id": cid, "session_hint": sh, "event_type": "purchase",
                    "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                    "segment_truth": customer_segment, "sku": lead_sku, "offer_id": offer_id,
                    "promo_code_entered": (
                        f"{offer['offer_code']}+STACK" if stacked_extra_pct > 0 else offer["offer_code"]
                    ),
                    "cart_value_inr": calc["gross_subtotal_inr"],
                    "order_id": oid, "payment_mode": payment_mode, "items": enriched_items,
                    "discount_inr": calc["discount_inr"], "gift_cogs_inr": calc["gift_cogs_inr"],
                    "stacked_flag": stacked_extra_pct > 0, "repeat_30d": offer_id == "FREE_MINI",
                    "source_system": "storefront_lab",
                }
            )
            if stacked_extra_pct <= 0:
                events.append(
                    {
                        "event_id": f"ev_live_{uuid.uuid4().hex[:10]}",
                        "event_ts": (now + timedelta(hours=64 if simulate_late_rto else 48)).isoformat(),
                        "customer_id": cid, "session_hint": sh, "event_type": "rto_update",
                        "channel": "d2c_web", "device": "desktop", "city_tier": "metro",
                        "segment_truth": customer_segment, "sku": lead_sku, "offer_id": offer_id,
                        "order_id": oid, "payment_mode": payment_mode,
                        "rto_status": "rto" if simulate_late_rto else "delivered",
                        "repeat_30d": False if simulate_late_rto else (offer_id == "FREE_MINI"),
                        "source_system": "courier_webhook_v1",
                    }
                )
            res = self.ingest_live_events(events, rebuild_dbt=True)
            res["order_id"] = oid
            res["pricing"] = calc
            res["policy_breach_flagged"] = res["batch"]["policy_breaches_flagged"] > 0
            res["blocked_by_dlq"] = res["batch"]["quarantined_to_dlq"] > 0
            # Optional REST auto-push (no-op unless DATABRICKS_* or AZURE_STORAGE_SAS_URL env vars are set)
            res["cloud_sync"] = push_events_to_cloud(events, label=oid)
            return res

    def inject_chaos(self, kind: str) -> dict[str, Any]:
        """Inject a concrete data-engineering failure scenario to prove pipeline resilience."""
        with self._lock:
            now = datetime.now(timezone.utc)
            events: list[dict[str, Any]] = []
            if kind == "duplicate_retry":
                row = self._query_all("SELECT event_id, event_ts, customer_id, session_hint, event_type, sku, offer_id, cart_value_inr FROM raw.raw_events LIMIT 1")
                if not row:
                    raise ValueError("No existing events to duplicate")
                base = row[0]
                dup = {
                    "event_id": base["event_id"],
                    "event_ts": now.isoformat(),
                    "customer_id": base["customer_id"],
                    "session_hint": base["session_hint"],
                    "event_type": base["event_type"],
                    "sku": base["sku"],
                    "offer_id": base["offer_id"],
                    "cart_value_inr": float(base["cart_value_inr"] or 0.0),
                    "source_system": "chaos_retry_webhook",
                }
                events = [dup, dict(dup)]
            elif kind == "coupon_stack":
                events = [{
                    "event_id": f"ev_chaos_stk_{uuid.uuid4().hex[:6]}",
                    "event_ts": now.isoformat(),
                    "customer_id": "cust_exploit_demo",
                    "session_hint": "sess_exploit_demo",
                    "event_type": "purchase",
                    "channel": "instagram_inapp",
                    "device": "mobile_android",
                    "city_tier": "tier2",
                    "offer_id": "CREATOR_25",
                    "promo_code_entered": "REEL25+SAVE200",
                    "cart_value_inr": 1180.0,
                    "order_id": f"ORD-CHAOS-{uuid.uuid4().hex[:5].upper()}",
                    "payment_mode": "cod",
                    "items": [{"sku": "MX-CURL-120", "qty": 1, "unit_price_inr": 625.0}, {"sku": "MX-SHMP-200", "qty": 1, "unit_price_inr": 555.0}],
                    "discount_inr": 495.0,  # 41.9% effective off!
                    "gift_cogs_inr": 0.0,
                    "stacked_flag": True,
                    "source_system": "chaos_lab",
                }]
            elif kind == "schema_drift":
                events = [{
                    "event_id": f"ev_chaos_drf_{uuid.uuid4().hex[:6]}",
                    "event_ts": now.isoformat(),
                    "customer_id": "cust_bot_scraper",
                    "session_hint": "sess_bot_01",
                    "event_type": "add_to_cart",
                    "sku": "MX-FLY-STICK",
                    "offer_id": "NO_DISCOUNT",
                    "unknown_payload_v99": "bot_fingerprint_xyz",
                    "source_system": "rogue_sdk_v99",
                }]
            elif kind == "negative_price":
                events = [{
                    "event_id": f"ev_chaos_neg_{uuid.uuid4().hex[:6]}",
                    "event_ts": now.isoformat(),
                    "customer_id": "cust_tamper_01",
                    "session_hint": "sess_tamper_01",
                    "event_type": "add_to_cart",
                    "sku": "MX-KIT-4STP",
                    "cart_value_inr": -1995.0,
                    "offer_id": "FLAT_200",
                    "source_system": "chaos_lab",
                }]
            elif kind == "bot_speed":
                events = [{
                    "event_id": f"ev_chaos_bot_{uuid.uuid4().hex[:6]}",
                    "event_ts": now.isoformat(),
                    "customer_id": "cust_scraper_bot",
                    "session_hint": "sess_scraper_bot",
                    "event_type": "offer_hover",
                    "offer_id": "CREATOR_25",
                    "dwell_ms": 8,
                    "hover_element": "coupon_drawer",
                    "interaction_mode": "desktop_hover",
                    "source_system": "headless_scraper",
                }]
            elif kind == "late_rto":
                delivered = self._query_all(
                    """
                    SELECT order_id, customer_id, session_hint, offer_id, payment_mode, order_ts
                    FROM main.fct_orders_net_margin
                    WHERE is_rto = false AND payment_mode = 'cod'
                    ORDER BY order_ts DESC
                    LIMIT 1
                    """
                )
                if not delivered:
                    raise ValueError("No delivered COD order available to flip to late RTO")
                ord_row = delivered[0]
                events = [{
                    "event_id": f"ev_chaos_rto_{uuid.uuid4().hex[:6]}",
                    "event_ts": (now + timedelta(hours=72)).isoformat(),
                    "customer_id": ord_row["customer_id"],
                    "session_hint": ord_row["session_hint"],
                    "event_type": "rto_update",
                    "order_id": ord_row["order_id"],
                    "offer_id": ord_row["offer_id"],
                    "payment_mode": "cod",
                    "rto_status": "rto",
                    "repeat_30d": False,
                    "source_system": "courier_late_webhook",
                }]
            else:
                raise ValueError(f"Unknown chaos kind: {kind}")

            return self.ingest_live_events(events, rebuild_dbt=True)

    def update_offer_scd2(
        self,
        offer_id: str,
        discount_pct: float | None = None,
        flat_off_inr: float | None = None,
        min_cart_inr: float | None = None,
        commission_rate: float | None = None,
        is_active: bool | None = None,
        change_reason: str = "Live merchandising adjustment",
    ) -> dict[str, Any]:
        """Update an offer attribute and run `dbt snapshot` to open a new SCD Type 2 row."""
        with self._lock:
            target = next((o for o in self.offers if o["offer_id"] == offer_id), None)
            if target is None:
                raise ValueError(f"Unknown offer_id: {offer_id}")

            if discount_pct is not None:
                target["discount_pct"] = round(float(max(0.0, min(0.30, discount_pct))), 4)
            if flat_off_inr is not None:
                target["flat_off_inr"] = round(float(max(0.0, min(800.0, flat_off_inr))), 2)
            if min_cart_inr is not None:
                target["min_cart_inr"] = round(float(max(0.0, min(5000.0, min_cart_inr))), 2)
            if commission_rate is not None:
                target["commission_rate"] = round(float(max(0.0, min(0.25, commission_rate))), 4)
            if is_active is not None:
                target["is_active"] = bool(is_active)

            target["version"] = int(target.get("version", 1)) + 1
            target["updated_at"] = utc_now_iso()
            target["updated_by"] = "growth_os_ui"
            target["change_reason"] = change_reason
            self._save_offers()

            sync_delta_to_duckdb(self.offers)
            dbt_res = run_full_dbt_build()
            self.last_dbt_result = dbt_res
            self.refresh_bandit()
            self._record_run(
                "scd2_offer_update",
                "ok" if dbt_res["ok"] else "failed",
                1,
                {"offer_id": offer_id, "new_version": target["version"], "reason": change_reason},
            )
            return {"offer": target, "dbt": dbt_res}

    def get_recent_events(
        self,
        limit: int = 50,
        since: str | None = None,
        event_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Read-only producer feed so ADF/Airflow can pull events over REST without cloud secrets in the app."""
        clauses: list[str] = []
        params: list[Any] = []
        if since:
            clauses.append("cast(ingested_at as timestamp) >= cast(? as timestamp)")
            params.append(since)
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT *
            FROM raw.raw_events
            {where_sql}
            ORDER BY ingested_at DESC, event_ts DESC
            LIMIT ?
        """
        params.append(int(limit))
        con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
        try:
            cur = con.execute(sql, params)
            cols = [d[0] for d in cur.description]
            out: list[dict[str, Any]] = []
            for row in cur.fetchall():
                rec = dict(zip(cols, row, strict=False))
                if rec.get("items_json"):
                    rec["items"] = json.loads(rec.pop("items_json"))
                else:
                    rec.pop("items_json", None)
                out.append(rec)
            return out
        finally:
            con.close()


store = OfferPulseStore()
