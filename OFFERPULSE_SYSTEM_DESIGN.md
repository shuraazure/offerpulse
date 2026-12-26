# OfferPulse — Complete Problem Statement & System Architecture Document (v1.3)

> **Tagline:** *Stop optimizing D2C promos for vanity CVR. Optimize for real, post-GST, post-RTO rupee contribution margin.*
> **Core Stack:** Azure Data Factory + ADLS Gen2 (deployed & Event-Grid triggered) · Databricks Free Edition (PySpark + Unity Catalog, `55/55 PASS`) · dbt (dual-target: DuckDB & Databricks SQL) · Apache Airflow (`12/12` green runs) · FastAPI · React/Vite/Tailwind · GitHub Actions · Docker/Render
> **Visual Diagrams (Editable Excalidraw + Retina PNGs):**
> - **Master Overview:** [PNG](docs/arch/png/OfferPulse_Architecture.png) · [Excalidraw](OfferPulse_Architecture.excalidraw)
> - **Layer 01 (DLQ vs Policy Flags):** [PNG](docs/arch/png/01_Ingestion_Contract_DLQ.png) · [Excalidraw](docs/arch/01_Ingestion_Contract_DLQ.excalidraw)
> - **Layer 02 (Silver, Merge & SCD2):** [PNG](docs/arch/png/02_Silver_Dedup_LateRTO_SCD2.png) · [Excalidraw](docs/arch/02_Silver_Dedup_LateRTO_SCD2.excalidraw)
> - **Layer 03 (Gold, GST 2.0 & Bandit):** [PNG](docs/arch/png/03_Gold_Margin_Timing_Bandit.png) · [Excalidraw](docs/arch/03_Gold_Margin_Timing_Bandit.excalidraw)
> - **Layer 04 (Airflow, CI & 100× Scale):** [PNG](docs/arch/png/04_Orchestration_CI_ScaleUp.png) · [Excalidraw](docs/arch/04_Orchestration_CI_ScaleUp.excalidraw)

![OfferPulse v1.3 Master Architecture](docs/arch/png/OfferPulse_Architecture.png)

> [!IMPORTANT]
> **Transparency & Non-Affiliation Notice**
> All traffic, orders, and courier statuses come from a **realistic synthetic clickstream simulator** modeled after Indian D2C textured-haircare unit economics. This is an independent portfolio project and is **not affiliated with Moxie Beauty**. Hidden customer segments remain known strictly inside the simulation harness so OfferPulse can benchmark an **Oracle Upper Bound** separately from its **zero-leakage Contextual Policy**.

---

## Table of Contents
1. [Problem Statement & Business Motivation](#1-problem-statement--business-motivation)
2. [High-Level System Architecture & Two-Mode Design](#2-high-level-system-architecture--two-mode-design)
3. [Domain Model: SKUs, Offers & Hidden Segments](#3-domain-model-skus-offers--hidden-segments)
4. [Layer 01 — Technical DLQ vs. Business Policy Anomalies](#4-layer-01--technical-dlq-vs-business-policy-anomalies)
5. [Layer 02 — Bronze & Silver Delta Lake (Native `MERGE INTO`)](#5-layer-02--bronze--silver-delta-lake-native-merge-into)
6. [Layer 03 — Dual-Target dbt, Incremental Merge, SCD2 & Data Quality](#6-layer-03--dual-target-dbt-incremental-merge-scd2--data-quality)
7. [Layer 04 — Indian D2C Unit Economics (18% GST + Prepaid PG RTO)](#7-layer-04--indian-d2c-unit-economics-18-gst--prepaid-pg-rto)
8. [Layer 05 — Two-Stage Contextual Bandit & Reward Maturity Gate](#8-layer-05--two-stage-contextual-bandit--reward-maturity-gate)
9. [Layer 06 — Serving API, 5-Tab UI & Chaos Lab](#9-layer-06--serving-api-5-tab-ui--chaos-lab)
10. [Layer 07 — Airflow DAG, CI/CD & Deployment](#10-layer-07--airflow-dag-cicd--deployment)
11. [Verified Reconciled Results (Single v1.3 Seed Run)](#11-verified-reconciled-results-single-v13-seed-run)
12. [Failure Modes, Guardrails & Security Considerations](#12-failure-modes-guardrails--security-considerations)
13. [100× Production Scale-Up Blueprint](#13-100-production-scale-up-blueprint)
14. [Repository Structure & Cross-Platform Runbook](#14-repository-structure--cross-platform-runbook)
15. [Key Design Decisions & Trade-Offs](#15-key-design-decisions--trade-offs)

---

## 1. Problem Statement & Business Motivation

Indian D2C beauty brands run volatile promo mechanics simultaneously: sitewide percentage off (`15%`), threshold rupee off (`₹200 off ≥ ₹899`), low-COGS free gifts (`Free Mini Stick ≥ ₹799`), multi-unit bundles (`B2G1`), and creator flash codes (`25% off + 10% commission`). Evaluating them on **CVR or Day-0 ROAS** creates seven real profit leaks:

1. **The CVR Trap:** Steep creator promos inflate CVR with low-intent COD buyers whose discounts, commissions, and RTOs destroy contribution margin.
2. **Discount Bleed:** Giving `15%–25%` off to buyers who would have converted at full price subsidizes existing demand.
3. **18% GST & Non-Refundable PG Fees:** Indian haircare MRP is GST-inclusive (`18%`), and payment gateways (Razorpay/Cashfree) generally do **not** refund MDR (`~2%`) when refunding a prepaid RTO. Ignoring both materially overstates margin.
4. **Late-Arriving COD/RTO Blindness:** Courier webhooks arrive **36–120 hours post-checkout**. A single COD RTO burns **₹206 pure cash**; immature Day-0 pending orders poison hourly bandit updates (**delayed-feedback bias**).
5. **DLQ vs. Finance P&L Corruption:** Dropping real >30% stacked-coupon orders into a technical DLQ silently under-reports real cash bleed vs. Shopify/ERP settlements. Technical quarantine and business policy breaches must be separated.
6. **Mutable Promo History & Attribution Drift:** Editing promo rows in place rewrites past attribution; inconsistent tie-breaking or `session_start_ts` vs. `order_ts` PIT anchors split sessions and orders across different promo versions.
7. **Skewed Timing Telemetry & Mobile Hover Caveat:** Idle tabs distort `mean()` latency (use `p50`/`p90`), and desktop hover does not exist on mobile (`~85%` of Indian D2C traffic), requiring explicit `desktop_hover` vs. `mobile_viewport` modeling.

---

## 2. High-Level System Architecture & Two-Mode Design

```mermaid
flowchart LR
    subgraph S1["01. Sources & Ingestion"]
        A1["Storefront Lab\nReal hover dwell_ms & toggles"]
        A2["Traffic Simulator\n4 segments + chaos"]
        A3["Courier RTO Webhooks\n+36–120h late arrivals"]
        A4["ADF Templates*\nLookup → ForEach Copy"]
    end

    subgraph S2["02. Contract Gate & Bronze Delta"]
        B1{"Pydantic / PySpark\nContract Gate"}
        B2[("bronze.events\nValid + Flagged Real Orders")]
        B3[("bronze.dlq\nTechnical Quarantine ONLY")]
    end

    subgraph S3["03. Silver Delta (Native MERGE)"]
        C1[("silver.events\nDeltaTable.merge(event_id)")]
        C2["raw_orders & raw_rto_updates\nSKU COGS + latest RTO"]
        C3["raw_offers\nPromo catalog (check SCD2)"]
    end

    subgraph S4["04. Dual-Target dbt (18 models, 1 snapshot, 36 tests)"]
        D1["dim_offer_scd2 →\nstg_offer_scd2_clean\n(1970-01-01 clamp)"]
        D2["int_sessions\n30m + arg_max + context_bucket"]
        D3{"Cart-Lock PIT Join\nsession_start_ts ∈ [from, to)"}
        D4["fct_orders_net_margin\n(INCREMENTAL MERGE, 7d lookback)\n18% GST + PG RTO + policy_breach"]
        D5["mart_ops_anomalies\n(Finance P&L alerts)"]
        D6["mart_bandit_training_set\n(120h mature + clean ONLY)"]
        D7["mart_contextual_bandit_stats\n& mart_offer_elasticity (Oracle)"]
    end

    subgraph S5["05. Two-Stage Bandit & Live OS"]
        E1["Beta-Binomial × Cond. Normal\nContextual (No Leakage) + Oracle\n10% Holdout Floor"]
        E2["FastAPI + React 18 UI\n(5 Interactive Tabs)"]
    end

    A1 & A2 & A3 --> B1
    A4 -.->|"Same schema contract"| B1
    B1 -->|"valid + policy-flagged orders"| B2
    B1 -->|"drift · bad types · <50ms bots"| B3
    B2 -->|"MERGE on event_id"| C1 --> C2
    C1 --> D2
    C3 -.-> D1
    D1 --> D3
    D2 --> D3
    C2 --> D4
    D3 --> D4
    D4 --> D5
    D4 --> D6 --> D7 --> E1 --> E2
```

### Honest Two-Mode Stack Map

| DE Layer | Live Public Demo (`\$0`, Single URL) | Repo Cloud / Local Artifacts |
|---|---|---|
| **Ingestion** | FastAPI + React `Storefront Lab` + Python simulator (`cloud_sync.py` disabled on Render) | `infra/adf/` metadata-driven ADF pipeline deployed & Event-Grid triggered (`adf-offerpulse-2026` + ADLS Gen2 `stofferpulse2026`) |
| **Lakehouse** | Python **`deltalake` (`delta-rs`)** with native **`DeltaTable.merge()`** (`_delta_log/`) | `databricks/01_bronze_ingest_dlq.py`, `02_silver_sessionize_merge.py`, `databricks.yml` |
| **SQL Engine** | **DuckDB** embedded OLAP | **Databricks Free Edition** Unity Catalog (`offerpulse_dev`) + Serverless Starter SQL Warehouse |
| **Transforms & QA** | **`dbt-core` + `dbt-duckdb`** (`dbt build`, **36/36 tests**) | Exact same SQL via **`dbt-databricks`** (`macros/cross_db.sql`, **`55/55 PASS`**) |
| **Orchestration** | In-app pipeline triggers + `raw.pipeline_runs` | `airflow/dags/offerpulse_e2e_dag.py` (`docker compose --profile airflow up`, REST auto-trigger, **`12/12` green runs**) |
| **Serving & UI** | Single multi-stage Docker (FastAPI + React/Tailwind) | `render.yaml` Blueprint (`plan: free`, `region: singapore`) |

> **Architectural note on DuckDB mirroring:** In the `\$0` container, Silver Delta tables are materialized into DuckDB's `silver.silver_events` (and `raw.*` staging tables) via PyArrow so zero external Delta extensions are needed. At 100× scale, dbt queries Unity Catalog managed Delta tables directly.

---

## 3. Domain Model: SKUs, Offers & Hidden Segments

### 3.1 Catalog (`offerpulse/catalog.py`)
| SKU | Name | Role | MRP (₹) | COGS (₹) |
|---|---|---|---:|---:|
| `MX-FLY-STICK` | On-The-Fly Finishing Stick | `hero_entry` | 495 | 148 |
| `MX-SHMP-200` | Gentle Cleansing Shampoo | `staple` | 555 | 166 |
| `MX-CURL-120` | Super Defining Curl Cream | `staple` | 625 | 188 |
| `MX-LVIN-150` | Featherlight Leave-In | `staple` | 545 | 164 |
| `MX-SGEL-100` | Flexi Hold Serum Gel | `styling` | 575 | 172 |
| `MX-WAX-075` | The Headliner Wax Stick | `styling` | 899 | 269 |
| `MX-TRIO-TRV` | Travel Curl Essentials Trio | `bundle` | 899 | 285 |
| `MX-KIT-4STP` | Full 4-Step Routine Kit | `bundle` | 1,995 | 598 |

### 3.2 Offers (`dim_offer_scd2`)
| `offer_id` | Code | Mechanic | Rule | Min Cart | Creator (Comm.) |
|---|---|---|---|---:|---|
| `NO_DISCOUNT` | `FULLPRICE` | `control` | 0% off (permanent ≥10% holdout) | ₹0 | `NONE` (0%) |
| `PCT_15` | `GLOW15` | `percent` | 15% off | ₹499 | `WAVES15` (8%) |
| `FLAT_200` | `SAVE200` | `flat` | ₹200 flat off | ₹899 | `NONE` (0%) |
| `FREE_MINI` | `FREEMINI` | `free_gift` | Free Mini Stick (MRP ₹249 / COGS ₹62) | ₹799 | `MINIWITHME` (7%) |
| `B2G1` | `CURLTRIO` | `b2g1` | Cheapest item free per 3 units | ₹1,000 | `NONE` (0%) |
| `CREATOR_25` | `REEL25` | `percent` | 25% off | ₹0 | `REEL25` (10%) |

### 3.3 Hidden Ground-Truth Segments (Simulation Oracle Only)
- `persuadable` (`36%`): Low full-price CVR (`11%`), strong `FREE_MINI` lift (`31%` CVR, `36%` D30 repeat), `4.5–12.5s` dwell.
- `sure_thing` (`24%`): High full-price CVR (`45%`), `0.9–2.2s` dwell — discounts are pure bleed.
- `bargain_hunter` (`22%`): Steep-promo seeker (`CREATOR_25` `36%` CVR), `68%` COD, **`34%` COD RTO**, `10–24s` dwell.
- `routine_loyalist` (`18%`): High AOV bundles, `4%` COD RTO, `63%` D30 repeat on `FREE_MINI`, `1.8–4.8s` dwell.

---

## 4. Layer 01 — Technical DLQ vs. Business Policy Anomalies

**Code:** `offerpulse/contracts.py` (`schema_version = "1.2"`) · `databricks/01_bronze_ingest_dlq.py` · `infra/adf/`

![Layer 01 — Technical DLQ vs Business Policy Anomalies](docs/arch/png/01_Ingestion_Contract_DLQ.png)

| Category | Reason Codes | Destination | Finance P&L? | Bandit Training? |
|---|---|---|---|---|
| **Technical Quarantine (DLQ)** | `SCHEMA_DRIFT`, `INVALID_EVENT_TYPE`, `SCHEMA_VIOLATION`, `INVALID_AMOUNT`, `INCOMPLETE_PURCHASE`, `INVALID_RTO_UPDATE`, `BAD_TIMESTAMP`, `BOT_SPEED_ANOMALY` (`dwell_ms < 50`), non-purchase `UNKNOWN_SKU` | `bronze.dlq` | No (unprocessable / non-human) | No |
| **Business Policy Anomalies** | `COUPON_STACK_BREACH` (`purchase` with `stacked_flag=True` or `discount/gross > offer.max_allowed_discount_pct` — `33.4%` for `B2G1`, `30.0%` for all others), `UNKNOWN_SKU_PURCHASE` | `silver.events` → `fct_orders_net_margin` + **`mart_ops_anomalies`** | **YES** (real cleared cash & inventory!) | **No** (excluded via `mart_bandit_training_set`) |

**Late-arriving SKU dimension:** When a real purchase contains an unrecognized SKU, `sync_delta_to_duckdb` inserts an inferred placeholder record in `raw_products` (`is_unknown_sku = true`, COGS estimated at `30%` fallback) so `dim_product` referential integrity holds and revenue is never silently dropped.

---

## 5. Layer 02 — Bronze & Silver Delta Lake (Native `MERGE INTO`)

**Code:** `offerpulse/pipeline.py` · `databricks/02_silver_sessionize_merge.py`

![Layer 02 — Native Delta MERGE, ingested_at Watermark & SCD2](docs/arch/png/02_Silver_Dedup_LateRTO_SCD2.png)

- **True ACID Delta Tables:** `bronze.events`, `bronze.dlq`, and `silver.events` all maintain `_delta_log/` transaction logs.
- **No O(N) Python RAM Dedup:** `offerpulse/pipeline.py` deduplicates intra-batch and then calls native **`deltalake.DeltaTable.merge()`** (`predicate="target.event_id = source.event_id"`, `.when_not_matched_insert_all().execute()`), matching PySpark `02_silver_sessionize_merge.py`.
- **SKU-level COGS & Late RTO Merge:** PySpark uses `explode("items")` joined on `sku` to `raw_products` for exact `base_cogs_inr`, and `MERGE INTO` on `order_id` guarded by `src.rto_event_ts >= tgt.rto_event_ts` so stale courier webhooks never overwrite newer terminal statuses.

---

## 6. Layer 03 — Dual-Target dbt, Incremental Merge, SCD2 & Data Quality

**Code:** `dbt_offerpulse/` (`18` models · `1` snapshot · `7` sources · `36` passing tests)

### 6.1 Cross-Engine Macros (`macros/cross_db.sql`)
| Macro | DuckDB SQL | Databricks SQL |
|---|---|---|
| `epoch_seconds(ts)` | `epoch(cast(ts as timestamp))` | `unix_timestamp(cast(ts as timestamp))` |
| `diff_seconds` / `diff_minutes` / `diff_hours` | epoch subtraction | unix_timestamp subtraction |
| `approx_quantile(col, q)` | `quantile_cont(col, q)` | `percentile_approx(col, q)` |
| `last_by_ts(val, ts)` | **`arg_max(val, ts)`** | **`max_by(val, ts)`** |
| `days_ago_expr(ts, n)` | `(ts - interval 'n days')` | `(ts - interval n days)` *(preserves `TIMESTAMP`)* |
| `hours_ago_expr(ts, n)` | `(ts - interval 'n hours')` | `(ts - interval n hours)` |
| `as_string(expr)` | `cast(expr as varchar)` | `cast(expr as string)` |

### 6.2 SCD Type 2 Hardening (`dim_offer_scd2` → `stg_offer_scd2_clean`)
1. **`strategy='check'`** on economic columns (`discount_pct`, `flat_off_inr`, `min_cart_inr`, `free_gift_cogs_inr`, `commission_rate`, `is_active`) with `invalidate_hard_deletes=True` — catches silent edits even if `updated_at` is forgotten (verified in testing!).
2. **`stg_offer_scd2_clean.sql`** clamps the earliest version per `offer_id` to `1970-01-01 00:00:00` (`row_number() = 1`), eliminating orphan historical backfills.
3. **Cart-Lock PIT Alignment:** Both `int_offer_exposures_pit` and `int_orders_reconciled` join against `stg_offer_scd2_clean` using **`session_start_ts`** so a shopper starting at 11:55 AM and checking out at 12:05 PM after a noon edit maps to the exact same offer version in `fct_sessions` and `fct_orders_net_margin`.

### 6.3 Incremental Late-Arriving Fact (`fct_orders_net_margin.sql`)
Configured as `materialized='incremental'`, `unique_key='order_id'`, `incremental_strategy='merge'`, `on_schema_change='sync_all_columns'` with `-- depends_on: {{ ref('stg_rto_updates') }}`. On incremental runs, it re-scans orders where:
- `order_ts >= max(order_ts) - 7 days` (**rolling lookback watermark**), **OR**
- `order_id IN (SELECT order_id FROM stg_rto_updates WHERE ingested_at >= coalesce(max(last_reconciled_at), '1970-01-01') - 1 hour)` (**processing-time watermark** — never drops 3–4 day delayed courier outage backfills, unlike event-time `rto_event_ts`!).

### 6.4 Deterministic Last-Touch Attribution (`int_sessions.sql`)
Uses `last_by_ts(offer_id, event_ts)` (`arg_max` / `max_by`) inside every stage priority tier: `purchase → checkout_start → add_to_cart → page_view → fallback`. Computes observable **`context_bucket`** (`returning`, `new_instant`, `new_comparing`, `new_hesitating`) strictly from pre-checkout signals.

### 6.5 Automated Quality Gates (`36/36` Passing, `0` Warnings)
- **32 generic tests** (`unique`, `not_null`, `relationships`, `accepted_values` on `payment_mode`, `rto_status`, `hesitation_bucket`, `context_bucket`).
- **4 custom singular tests:**
  1. `assert_no_coupon_stack_breach.sql` — 0 **unflagged** (`policy_breach_flag = false`) orders exceed their **offer's** ceiling (`max_allowed_discount_pct`: `33.4%` for `B2G1`, `30.0%` for others).
  2. `assert_no_orphan_offer_pit.sql` — every session resolves cleanly to a `stg_offer_scd2_clean` window.
  3. `assert_unique_event_ids.sql` — 0 duplicate `event_id`s in `stg_events`.
  4. `assert_human_hover_dwell.sql` — 0 `offer_hover` rows in Silver have `dwell_ms < 50`.

---

## 7. Layer 04 — Indian D2C Unit Economics (18% GST + Prepaid PG RTO)

Implemented identically in `offerpulse/simulator.py` (analytic ground truth) and `dbt_offerpulse/models/intermediate/int_orders_reconciled.sql`:

- `net_paid = max(0, gross_subtotal - discount_inr)`
- `ship_rev = 0 if net_paid >= ₹699 else ₹59`
- **18% GST Stripped:** `net_paid_ex_gst = net_paid / 1.18`, `ship_rev_ex_gst = ship_rev / 1.18`, `gst_liability = (net_paid + ship_rev) - (net_paid_ex_gst + ship_rev_ex_gst)`
- `pg_fee = 0.02 * (net_paid + ship_rev)` (prepaid) | `cod_fee = ₹32` (COD)
- `creator_commission = net_paid_ex_gst * commission_rate` on **delivered** orders only (`₹0` on RTO)

**Delivered Order:**
$$\text{Net Margin} = (\text{Net Paid}_{\text{ex-GST}} + \text{Ship Rev}_{\text{ex-GST}}) - \text{Base COGS} - \text{Gift COGS} - ₹68\text{ fwd} - \text{PG/COD Fee} - \text{Creator Comm}$$

**Returned Order (`is_rto = true`):**
- **COD RTO:** $-(₹68\text{ fwd} + ₹32\text{ COD} + ₹78\text{ rev} + ₹28\text{ dmg}) = -₹206$
- **Prepaid RTO:** $-(₹68\text{ fwd} + ₹78\text{ rev} + ₹28\text{ dmg} + \text{non-refundable } 2\%\text{ PG MDR})$

> **India GST 2.0 (Effective Sept 22, 2025) Note:** `dim_product` carries per-SKU `gst_rate` (**`0.05` on `MX-SHMP-200` & `MX-LVIN-150` under HSN 3305**; **`0.18` on styling creams, gels, serums & wax sticks**). The aggregated order-level waterfall uses `/ 1.18` for simplicity across mixed baskets; in production, GST is computed at the **order-line SKU grain** to handle the 5% vs. 18% split and mixed-supply kit rules accurately.

---

## 8. Layer 05 — Two-Stage Contextual Bandit & Reward Maturity Gate

**Code:** `offerpulse/bandit.py` · `mart_bandit_training_set.sql` · `mart_contextual_bandit_stats.sql`

![Layer 03 — Gold Star Schema, GST 2.0 Waterfall & 2-Stage Bandit](docs/arch/png/03_Gold_Margin_Timing_Bandit.png)

1. **Cohort-Level Reward Maturity Gate (`mart_bandit_training_set`):** Gates at the **session-cohort level** (`session_start_ts <= max(session_start_ts) - 120 hours`) so **both** converted and non-converted sessions from the exact same mature window enter together (eliminates selection bias vs mixing 0-hour non-converters with 120-hour-only converters!). Also excludes `policy_breach_flag = true` and `is_unknown_sku = true`.
2. **Two-Stage Zero-Inflated Posterior (2,000 MC draws):**
   - Stage 1 (Conversion): $p \sim \text{Beta}(1.5 + k,\; 8.5 + (n - k))$
   - Stage 2 (Conditional Margin $\mid$ converted): $m \sim \mathcal{N}(\mu_n, \sigma_n^2)$ with prior $\mu_0 = ₹360$, $\sigma_0 = ₹220$
   - Expected reward draw: $r = p \cdot m$ (handles `~80%` exact-₹0 mass and `-₹206` left tail far better than a single Normal posterior).
3. **Contextual Policy vs. Oracle Benchmark (Two Serving Moments):**
   - **Page-load initial offer:** uses strictly pre-session features (`is_new_customer`, `channel`, `device`, `city_tier`) — known *before* rendering the page.
   - **In-session behavioral nudge:** uses real-time `context_bucket` (`new_instant`, `new_comparing`, `new_hesitating`, `offer_toggle`) to decide whether to trigger an exit-intent / cart-drawer nudge (or suppress discounts for `new_instant` shoppers already adding to bag!).
   - **Oracle Benchmark (Simulation-Only Upper Bound):** keyed on hidden `segment_truth` strictly to verify convergence & regret against the analytic true winner.
4. **Permanent `10%` `NO_DISCOUNT` Holdout Floor** across both policies so causal uplift & discount bleed remain continuously measurable.

---

## 9. Layer 06 — Serving API, 5-Tab UI & Chaos Lab

- **FastAPI (`offerpulse/api.py`):** `GET` (`/api/health`, `/api/catalog`, `/api/overview`, `/api/timing`, `/api/watchdog`, `/api/lineage`, `/api/stack-artifacts`, `/api/cloud-sync/status`, `/api/events/recent`) + `POST` (`/api/simulate`, `/api/storefront/checkout`, `/api/chaos`, `/api/offers/{offer_id}`, `/api/reset`) + static SPA fallback.
- **React 18 + Tailwind UI (`frontend/`, 5 Clean Live Tabs):**
  - **Elasticity OS:** KPI strip, CVR trap chart, **Contextual (No Leakage) vs. Oracle Upper Bound** router toggle, Segment × Offer heatmap.
  - **Storefront Lab:** 8 SKUs w/ bespoke SVG packaging, live hover/toggle stopwatch, prepaid/COD, late-RTO & coupon-stack toggles, optional auto-trigger status readout when cloud env vars are set.
  - **Timing Lab:** `85%` mobile dwell vs `15%` desktop hover split, `p50`/`p90` KPIs, Converted vs Abandoned latency chart, Segment timing fingerprints, Hesitation Buckets, and live browser session log.
  - **Margin & RTO:** Waterfall (with **18% GST Stripped** line!), Day-0 vs Post-RTO chart, late RTO order table.
  - **DLQ & SCD2:** 6-button Chaos Lab, Delta table versions, SCD2 Offer Editor + timeline, **`mart_ops_anomalies` (Policy Breaches)** table, and **`bronze.dlq` (Technical Quarantine)** raw JSON inspector.
  - *(Note: `DbtLineageHub.tsx` and `/api/lineage` + `/api/stack-artifacts` remain in-repo/API while removed from the public 5-tab navbar for a cleaner internal-OS look.)*

---

## 10. Layer 07 — Airflow DAG, CI/CD & Deployment

![Layer 04 — Airflow DAG, CI/CD & 100x Scale-Up Path](docs/arch/png/04_Orchestration_CI_ScaleUp.png)

- **Why `dbt build` in the web app vs. separate tasks in Airflow:** The live web app executes `dbt build` for fast, single-shot atomic refreshes on user clicks; **Airflow** (`airflow/dags/offerpulse_e2e_dag.py`) intentionally splits `dbt_snapshot_scd2 → dbt_run_star_schema → dbt_test_hard_gate` into separate tasks inside a `TaskGroup` for granular retries, task-level SLA alerting, and failure isolation.
- **Airflow DAG (`@hourly`, `max_active_runs=1`):** `FileSensor` → `ingest_contract_and_dlq` → `dlq_spike_guardrail` (`>15%` fails task) → `dbt_quality_gated_marts` → `refresh_thompson_bandit`.
- **GitHub Actions (`.github/workflows/ci.yml`):** `ruff` + `pytest -v` (full isolated `dbt build`) + `npm run build` on every push.
- **Docker / Render (`Dockerfile`, `render.yaml`):** Multi-stage Node 22 → Python 3.12 container serving UI + API on a single public URL.

---

## 11. Verified Reconciled Results (Single v1.3 Seed Run)

Every table below comes from **one single deterministic seed run (`seed = 42`)** — verified with `ruff` (**0 errors**), `pytest` (**16/16 passed**), Run 1 full `dbt build` (**36/36 passed**), Run 2 incremental merge `dbt build` (**36/36 passed**), and **`dbt-databricks` (`55/55 PASS`, `121.59s`)** on Unity Catalog (`offerpulse_dev`).

### 11.1 Disjoint Mutually-Exclusive Reconciliation
| Stage | Sessions | Orders | Check |
|---|---:|---:|---|
| **Total (Finance P&L — `fct_sessions` / `fct_orders_net_margin`)** | **`1,804`** | **`362`** | `100%` |
| − Immature cohort (`session_start_ts > max - 120h`, incl. `4` recent `42.9%` chaos stacked orders) | `923` | `184` | Held out as full cohort (0 selection bias!) |
| − Mature policy-breach / unknown-SKU rows | `0` | `0` | All `28` `B2G1` `33.3%` orders are now legitimate! |
| **= Clean Mature Training Set (`mart_bandit_training_set`)** | **`881`** | **`178`** | `923 + 0 + 881 = 1,804` ✓ · `184 + 0 + 178 = 362` ✓ |

### 11.2 Overall KPIs (Exact P&L)
| Metric | Value | Reconciliation Check |
|---|---:|---|
| Total Sessions / Orders / CVR | `1,804` / `362` / `20.07%` | `1,800` hover-tracked + `4` `no_hover` chaos stacked orders |
| Gross Revenue / Discounts / Net Paid | `₹506,333` / `₹78,321` / `₹428,012` | `506,333 − 78,321 = 428,012` ✓ |
| **18% GST Stripped** *(HSN 3305 5% noted above)* | **`₹65,407`** | Stripped from GST-inclusive MRP & shipping rev |
| Realized Net Contribution Margin | **`₹139,558`** | Post-GST, post-COGS, post-fees, post-RTO |
| COD Share / RTO Rate / RTO Burn | `32.32%` / `7.73%` / `₹5,696` | Incl. ₹206 COD RTO & ₹174 + 2% PG Prepaid RTO |
| Day-30 Repeat / AOV | `32.32%` / `₹1,399` | Across all 362 orders |
| Oracle Bleed Proxy *(sim-only)* | `₹45,953` | Discounts on `sure_thing` + `routine_loyalist` |
| **Policy Breach Orders (`mart_ops_anomalies`)** | **`4`** | ONLY the 4 genuine `42.9%` `COUPON_STACK_BREACH` chaos orders! |
| Technical Quarantine (`bronze.dlq`) | `55` | Strictly drift, bad types, negative ₹, unknown click SKUs, `<50ms` bots |

### 11.3 Offer Leaderboard (`mart_offer_elasticity` — Cohort-Mature, Uncensored `B2G1` 33.4% Cap)
*(Sums exactly: `146+172+137+128+150+148 = 881` sessions ✓ · `36+42+24+22+14+40 = 178` orders ✓)*

| Offer | Imps | Orders | CVR % | Margin/Imp (₹) | RTO % | D30 Repeat % |
|---|---:|---:|---:|---:|---:|---:|
| **`B2G1`** *(uncensored, 33.4% cap)* | 146 | 36 | 24.7% | **`₹131.6`** | 8.3% | 19.4% |
| **`PCT_15`** | 172 | 42 | 24.4% | `₹82.4` | 2.4% | 16.7% |
| **`FLAT_200`** | 137 | 24 | 17.5% | `₹69.7` | 8.3% | 29.2% |
| **`FREE_MINI`** *(small `n=128`)* | 128 | 22 | 17.2% | `₹63.5` | 13.6% | 27.3% |
| **`NO_DISCOUNT`** | 150 | 14 | 9.3% | `₹55.0` | 14.3% | 35.7% |
| **`CREATOR_25`** *(CVR Trap)* | 148 | 40 | **`27.0%`** | **`₹48.9`** | **`15.0%`** | 47.5% |

### 11.4 Two-Stage Router Readout (v1.3 Unskewed Cohort)
- **Contextual Policy (In-Session Nudge — Zero Leakage):** `returning → B2G1`, `new_instant → B2G1`, `new_comparing → CREATOR_25`, `new_hesitating → B2G1` *(small-sample variance at `n=881` mature sessions across 4×6 cells)*.
- **Oracle Benchmark (`segment_truth` Upper Bound):** **`2/4` exact segment matches** · `avg_regret ₹18.10/imp` vs naive CVR `₹135.85/imp` (**`₹117,750` saved / 1k imps** upper bound). `tests/test_bandit.py` verifies `4/4` matches & `₹0` regret at `n=6,000/arm`.

### 11.5 Decision-Latency & Dwell Telemetry (`Timing Lab`)
`1,800` hover-tracked sessions · `540` desktop hover vs `3,150` mobile viewport dwell events (**`85%` mobile**) · `p50` dwell **`16.2s`** (`p90` `52.6s`) · `p50` hover→bag **`23.0s`** · `p50` bag→checkout **`44.0s`** · `p50` hover→order **`78.0s`** (`p90` `210.1s`).

| Segment | `n` | `p50` Dwell | `p50` Hover→Bag | `p50` Hover→Order | Avg Toggles | RTO % |
|---|---:|---:|---:|---:|---:|---:|
| `sure_thing` | 441 | `1.6s` | `15.5s` | `72.0s` | `0.00` | `3.9%` |
| `routine_loyalist` | 333 | `5.0s` | `14.0s` | `64.0s` | `0.09` | `5.7%` |
| `persuadable` | 625 | `21.6s` | `55.0s` | `166.0s` | `0.95` | `6.0%` |
| `bargain_hunter` | 401 | **`49.9s`** | **`122.5s`** | **`311.0s`** | **`1.25`** | **`34.3%`** |

| Hesitation Bucket | Sessions | CVR % | Avg Toggles | RTO % | Margin/Imp (₹) |
|---|---:|---:|---:|---:|---:|
| `instant_lt3s` | 510 | **`32.5%`** | `0.00` | **`3.6%`** | **`₹168.4`** |
| `comparing_3_10s` | 269 | `21.9%` | `0.13` | `6.8%` | `₹67.2` |
| `hesitating_gt10s` | 1,021 | `13.0%` | `1.07` | **`13.5%`** | **`₹34.5`** |
| `no_hover` *(chaos)* | 4 | `100.0%` | `0.00` | `0.0%` | `₹102.1` |

*(Check: `510 + 269 + 1,021 + 4 = 1,804` sessions ✓)*

---

## 12. Failure Modes, Guardrails & Security Considerations

| Failure Mode | Detection / Guardrail | Residual Risk |
|---|---|---|
| Real `>30%` promo bug corrupts P&L | Tagged `policy_breach_flag=true`, preserved in `fct_orders_net_margin`, alerted in `mart_ops_anomalies`, excluded from bandit | Needs Slack/PagerDuty alert hook in production |
| Delayed COD RTO poisons bandit | `mart_bandit_training_set` gates on terminal webhook OR `≥120h` age | Very slow couriers (`>120h`) could be imputed with historical channel RTO rate |
| Unrecognized SKU on paid order | Late-arriving inferred placeholder SKU (`is_unknown_sku=true`, `30%` est. COGS) | Reconcile backfilled COGS once ERP master syncs |
| Duplicate webhooks | Native `delta-rs` & PySpark `MERGE INTO` on `event_id` + `assert_unique_event_ids` | Depends on upstream stable `event_id` |
| Silent promo edit missing `updated_at` | `strategy='check'` SCD2 + `1970-01-01` clamp + cart-lock `session_start_ts` PIT join | Requires clean `offer_id` immutability |
| Secret leakage | `.gitignore` blocks `.env`, `profiles.yml`, `data/`, and local draft notes; public demo uses DuckDB | Add SSO/OIDC before exposing real business P&L |

---

## 13. 100× Production Scale-Up Blueprint

| Layer | Live Demo (`\$0`, Single URL) | 100× Production Scale |
|---|---|---|
| Ingestion | FastAPI batch ingest | Kafka / Azure Event Hubs + Databricks Auto Loader |
| Lakehouse | Local `delta-rs` (`DeltaTable.merge()`) | ADLS Gen2 / S3 + Unity Catalog Managed Delta Tables |
| SQL Engine | DuckDB (`dbt-duckdb`, interactive sandbox) | Databricks SQL Warehouse / ClickHouse (BI) + Redis / Postgres (sub-50ms storefront serving) |
| Orchestration | Docker Compose Airflow (`LocalExecutor`) | Managed Airflow (MWAA/Astronomer) / Databricks Workflows |
| Bandit Serving | Batch two-stage Beta-Binomial × Normal (`120h` cohort gate) | Online Feature Store (Redis / Feast) + real-time LinUCB / Two-Stage Thompson API (w/ delayed-RTO imputation) |
| Browser Telemetry | `POST` array on checkout | Batched `navigator.sendBeacon` + CDN collector + WAF |

---

## 14. Repository Structure & Cross-Platform Runbook

```text
offerpulse/
├── OFFERPULSE_SYSTEM_DESIGN.md          # Complete v1.3 specification
├── OfferPulse_Architecture.excalidraw   # Master icon-rich Excalidraw diagram
├── Makefile · Dockerfile · docker-compose.yml · render.yaml · pyproject.toml
├── .github/workflows/ci.yml             # ruff + pytest + dbt build + vite build
├── docs/arch/                           # 4 deep-dive Excalidraw files + png/ exports (5 retina PNGs)
├── offerpulse/                          # FastAPI, contracts, Delta MERGE, simulator, 2-stage bandit, cloud_sync
├── dbt_offerpulse/                      # 18 models, 1 check-SCD2 snapshot, 36 tests (dual-target)
├── databricks/                          # Asset Bundle + PySpark Delta notebooks + guide
├── airflow/dags/offerpulse_e2e_dag.py   # Hourly DAG w/ DLQ spike gate & TaskGroup
├── infra/adf/                           # ADF metadata-driven pipeline + Key Vault/Jobs Web Activity
├── frontend/                            # React 18 + Vite + Tailwind + Recharts (5 live tabs)
├── scripts/                             # Excalidraw generators, PNG exporter, trace & cloud-push CLIs
└── tests/                               # 16 pytest tests (contracts, B2G1 cap, MERGE, dbt, bandit, cloud_sync, API)
```

```bash
make install      # Install Python deps + frontend npm packages
make dev          # Run single-URL app at http://localhost:8000
make test         # Run pytest (contracts, Delta MERGE replay, dbt build, 2-stage bandit, API)
make lint         # Run ruff
make build        # Build React SPA into frontend/dist
make up-airflow   # Launch Docker stack + Apache Airflow (http://localhost:8080)
make diagrams     # Regenerate all 5 Excalidraw diagrams
```

---

## 15. Key Design Decisions & Trade-Offs

1. **Keeping `>30%` stacked-coupon purchases out of `bronze.dlq`:**
   A DLQ is for *technically unprocessable* events. If a customer checked out and paid at 40% off due to a bug, the cash and inventory still moved — dropping it breaks P&L reconciliation. Flagging `policy_breach_flag=true` keeps the row in `fct_orders_net_margin`, alerts Ops via `mart_ops_anomalies`, and excludes it only from bandit training.
2. **Separating `segment_truth` (Oracle) from observable routing:**
   Routing live traffic on a hidden label would be oracle leakage. The `segment_truth` policy is strictly an **Oracle Upper Bound** simulation benchmark; the deployable **Contextual Policy** routes solely on observable `context_bucket` (`returning`, `new_instant`, `new_comparing`, `new_hesitating`).
3. **Cohort-level `≥120h` maturity gate for delayed COD RTOs:**
   Pending Day-0 COD orders appear profitable before late RTO webhooks arrive. `mart_bandit_training_set` gates at the **session-cohort level** (`session_start_ts <= max(session_start_ts) - 120 hours`) so both converters and non-converters from the same mature window enter together with zero selection bias.
4. **Two-stage bandit vs. single Normal-Normal posterior:**
   Margin per impression is `~80%` exact `₹0` and bimodal (`-₹206` vs `+₹300–₹1,200`). Splitting into `Beta-Binomial(CVR) × Normal(Margin | converted)` converges much more stably at low `n`.
5. **`strategy='check'` SCD2 + `1970-01-01` clamp + `session_start_ts` PIT anchor:**
   `strategy='check'` catches promo edits even when `updated_at` isn't bumped; clamping `v1` to `1970-01-01` prevents orphan historical backfills; anchoring both sessions and orders to `session_start_ts` guarantees cart-lock consistency across noon promo edits.
6. **Incremental `MERGE` watermarked on processing time (`ingested_at`):**
   `fct_orders_net_margin` merges on `order_id` with a 7-day rolling lookback **OR** any `order_id` receiving a fresh `stg_rto_updates` record based on **processing time** (`ingested_at >= coalesce(max(last_reconciled_at), '1970-01-01') - interval 1 hour`, never event time!) — plus `-- depends_on: {{ ref('stg_rto_updates') }}` so dbt builds the DAG reliably on incremental runs.
7. **Indian D2C GST stripping & non-refundable prepaid PG fee:**
   Indian haircare MRP is 18% GST-inclusive (skipping GST overstates rupee margin by ~15.25%), and Indian payment gateways typically do not refund MDR (`~2%`) on prepaid RTO refunds.
8. **`dbt build` in the app vs. split tasks in Airflow:**
   Single-shot atomicity for interactive UI clicks vs. granular retries and task-level SLA alerting inside scheduled Airflow orchestration.
