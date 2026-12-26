# OfferPulse Engineering Deep Dive & Video Walkthrough Guide

> **Transparency & Non-Affiliation Notice:** OfferPulse is an independent portfolio project I built for my **Moxie Beauty Data Engineer** application (application deadline: **27 December 2026**). It is **not affiliated with Moxie Beauty**. Every clickstream session, cart, order, and courier webhook runs on a deterministic synthetic D2C generator (seed `42`) modeled around Indian textured-haircare unit economics, SKU price points, GST slabs, and COD return-to-origin (RTO) logistics.

---

## 1. Why I Built OfferPulse

Most D2C analytics portfolios stop at counting orders or plotting conversion rate (CVR). When I started thinking about what actually keeps a data engineer and growth team awake at an Indian D2C haircare brand, I realized that **optimizing promos for conversion rate or Day-0 ROAS actively destroys real contribution margin**.

Indian D2C beauty brands juggle five or six promotional mechanics at the same time: sitewide percentage discounts (`PCT_15`), minimum-cart rupee-off thresholds (`FLAT_200` on carts at or above `₹899`), low-COGS free gifts (`FREE_MINI` on carts at or above `₹799`), multi-unit bundles (`B2G1`), and creator flash codes (`CREATOR_25` with a `25%` discount plus a `10%` creator commission). When a warehouse only evaluates those offers on Day-0 CVR, five silent profit leaks compound underneath:

1. **The CVR Trap:** Steep creator discounts drive high checkout volume from bargain hunters who lean heavily on Cash on Delivery (COD). Once courier RTOs, creator commissions, and discounts settle, the highest-CVR offer often produces the lowest contribution margin per impression.
2. **Discount Bleed:** Handing `15%` to `25%` off to high-intent buyers who would have converted at full price (`NO_DISCOUNT`) subsidizes organic demand instead of creating incremental revenue.
3. **18% GST & Non-Refundable Payment Gateway Fees:** Indian haircare MRP is GST-inclusive (`18%`, with shampoo HSN 3305 dropping to `5%` under India GST 2.0 on 22 September 2025). On top of that, Indian payment gateways like Razorpay or Cashfree generally do not refund the ~`2%` Merchant Discount Rate (MDR) when a prepaid order goes RTO and gets refunded.
4. **Delayed Courier Reality (36–120 Hours):** A COD order looks profitable on checkout day, then burns `₹206` in pure logistics cash (`₹68` forward shipping, `₹32` COD handling, `₹78` reverse shipping, and `₹28` damage write-off) three to five days later when the courier marks it RTO. Any bandit or attribution table reading Day-0 numbers gets poisoned by delayed-feedback bias.
5. **Silent Financial Corruption in DLQs & Mutable Promo Tables:** If a real customer exploits a stacked coupon over `30%`, dropping that order into a dead-letter queue makes the data warehouse disagree with Razorpay and Shopify bank settlements. Conversely, updating a promo discount in place without Slowly Changing Dimension Type 2 (SCD2) history rewrites historical attribution.

OfferPulse is my end-to-end answer to all five problems: an operational lakehouse and promo elasticity OS that reconciles Indian D2C unit economics from raw clickstream JSONL through Delta Lake, dual-target dbt (DuckDB and Databricks), Apache Airflow, Azure Data Factory, and a Two-Stage Zero-Inflated Thompson Sampling router.

---

## 2. Honest YouTube Inspirations & Master Architecture Overview

Before writing a single line of OfferPulse, I watched two end-to-end data engineering videos on YouTube to see how creators structure modern medallion lakehouse demos:

- **Ansh Lamba** — *"Uber End-To-End Data Engineering Project (2026) | Azure Databricks Streaming Project"* (`https://www.youtube.com/watch?v=5KIbhHo6GJA`)
- **Data Engineering Simplified** — *"SWIGGY Data Pipeline | End To End Data Engineering Project In Snowflake"* (`https://youtu.be/IktHL33Wgug`)

I want to be 100% transparent about what came from those inspirations and what I deliberately built differently. Those videos inspired me to frame an end-to-end D2C business workflow rather than isolated SQL scripts, and to show how raw operational events flow through Bronze, Silver, and Gold layers with orchestration and data quality gates. However, **OfferPulse did not copy Delta Live Tables (DLT), Databricks Append Flow, or AUTO CDC**. Instead, I implemented explicit, portable, inspectable transformations across every layer:

- **Batch / Micro-Batch Delta `MERGE INTO`:** Implemented twice with identical semantics—using native `deltalake` (`delta-rs`) `DeltaTable.merge` in `offerpulse/pipeline.py` (`487` lines) for the fast interactive OS, and PySpark `DeltaTable.forName` `merge` in `databricks/02_silver_sessionize_merge.py` (`135` lines) for Unity Catalog on Databricks Free Edition—matching target and source on `event_id` and inserting only unmatched rows.
- **`dbt snapshot` SCD Type 2:** Implemented in `dbt_offerpulse/snapshots/dim_offer_scd2.sql` (`45` lines) using the `check` strategy over economic offer columns with `invalidate_hard_deletes` enabled, rather than relying on platform-locked AUTO CDC magic.
- **Processing-Time Watermarked Incremental `MERGE`:** Implemented in `dbt_offerpulse/models/marts/fct_orders_net_margin.sql` (`30` lines) using dbt's `incremental` materialization with the `merge` strategy keyed on `order_id`, a 7-day rolling `order_ts` lookback, and an `ingested_at` processing-time watermark referencing `stg_rto_updates`.

![OfferPulse Master End-to-End Architecture](docs/arch/png/OfferPulse_Architecture.png)

### How to Read the Master Architecture Diagram

The master diagram maps the complete OfferPulse system left-to-right across two execution modes that share the exact same domain rules and SQL models:

1. **Interactive Public OS Mode (Render / Local Docker):** FastAPI (`offerpulse/api.py`, `208` lines) + React 18 / Vite / Tailwind / Recharts (`frontend/src/App.tsx`, `239` lines) backed by `delta-rs` Bronze/Silver Delta tables and an embedded DuckDB warehouse materialized by `offerpulse/pipeline.py`. This keeps the public URL (`https://offerpulse.onrender.com/`) snappy—live checkouts, chaos injections, and SCD2 mutations finish a full `dbt build` in seconds on a single free Render container.
2. **Full Cloud & Orchestration Mode:** Azure Data Factory (`adf-offerpulse-2026`) reading metadata-driven feeds from ADLS Gen2 (`stofferpulse2026`) via Event Grid triggers (`tr_on_new_landing_event`), Databricks Free Edition (`offerpulse_dev` Unity Catalog) running PySpark Bronze/Silver notebooks and `dbt-databricks` (`1.13.2`), and Apache Airflow (`2.10.4` in Docker with `LocalExecutor` and Postgres 16) orchestrating `offerpulse_e2e_dag` (`airflow/dags/offerpulse_e2e_dag.py`, `175` lines).

> **Diagram Export Date Note:** Three of the five Excalidraw PNGs—`OfferPulse_Architecture.png`, `01_Ingestion_Contract_DLQ.png`, and `04_Orchestration_CI_ScaleUp.png`—were exported on **24 December 2026** before the final v1.3 cleanup and auto-trigger commits (`e7f6d64`, `75edcc6`, and `5ea5b85`). Because of that, `OfferPulse_Architecture.png` and `04_Orchestration_CI_ScaleUp.png` still show `14/14` pytest (now **`16/16`** after I added `tests/test_cloud_sync.py`), `6 Tabs` (now **`5`** clean tabs after removing `dbt & Stack`), and `ADF Templates*`, while `01_Ingestion_Contract_DLQ.png` still displays `ADF Metadata-Driven* (template only · zero Azure spend)` in its producer box from right before I wired the live Azure ADF deployment, Event Grid trigger, and REST auto-trigger hooks. The underlying architecture is identical, and I call out those exact updates candidly in the video.

---

## 3. Live Cloud, Orchestration & Zero-Secrets Architecture

One of the hardest parts of building a public portfolio system that also touches real cloud services (Azure Data Factory, ADLS Gen2, Databricks Free Edition, and local Dockerized Airflow) is **never leaking secrets onto a public URL**.

### 3.1 Opt-In Cloud Sync & Read-Only Producer Feed (`offerpulse/cloud_sync.py`)

In `offerpulse/cloud_sync.py` (`220` lines), I built 100% opt-in REST publishers that fire automatically whenever someone clicks checkout in the `Storefront Lab` tab (`POST /api/storefront/checkout` in `offerpulse/api.py`, `208` lines) or runs `scripts/push_to_cloud.py` (`52` lines)—**only** when the corresponding environment variables are configured locally:

- **Databricks Files API + Jobs API (`_upload_databricks`):** Uploads the live order's JSONL batch via an HTTP `PUT` request to the Databricks Files API under `/Volumes/offerpulse_dev/landing/events` (authenticated by `DATABRICKS_HOST` and `DATABRICKS_TOKEN`) and, if `DATABRICKS_JOB_ID` is set, immediately triggers `POST /api/2.1/jobs/run-now`.
- **Azure ADLS Gen2 Blob REST API (`_upload_azure_adls`):** Uploads the same JSONL payload as a `BlockBlob` into the `landing` container under `shopify_web/events` using a container-scoped `AZURE_STORAGE_SAS_URL`.
- **Apache Airflow REST API (`_trigger_airflow`):** Calls `POST /api/v1/dags/{dag_id}/dagRuns` against `AIRFLOW_API_URL` (`offerpulse_e2e_dag` by default) using basic auth credentials (`AIRFLOW_USERNAME` and `AIRFLOW_PASSWORD` configured for `basic_auth,session`), passing a JSON `conf` payload containing a `source` field set to `storefront_lab` and a sanitized `label` field (such as `ORD-LIVE-51E0BB`).

On the public Render deployment (`https://offerpulse.onrender.com/`, defined in `render.yaml`, `10` lines, free plan in the Singapore region with `/api/health` configured as the health check path), none of those environment variables are set. `cloud_sync_status` returns boolean flags only and never logs, stores, or returns tokens, passwords, or SAS query strings. Meanwhile, `GET /api/events/recent` in `offerpulse/api.py` (backed by `store.get_recent_events` in `offerpulse/store.py`, `856` lines) exposes a clean read-only producer feed ordered by `ingested_at` and `event_ts` descending so external ADF or Airflow HTTP connectors can pull events without the web server holding any cloud credentials.

### 3.2 Azure Data Factory & ADLS Gen2 (`infra/adf/`)

In Azure, I provisioned resource group `rg-offerpulse`, ADLS Gen2 storage account `stofferpulse2026` (with Hierarchical Namespace enabled and three containers: `config`, `landing`, and `offerpulse-lakehouse`), and Data Factory `adf-offerpulse-2026`.

The repository templates under `infra/adf/` define the full metadata-driven ingestion pattern:

- `infra/adf/config_sample_metadata.json` (`30` lines) configures four feeds (`d2c_clickstream`, `courier_rto_webhooks`, `marketplace_settlements`, and `promo_catalog_sheet`) so onboarding a new source requires editing one metadata JSON row rather than cloning pipelines.
- `infra/adf/pipelines/pl_metadata_driven_d2c_ingest.json` (`226` lines) runs `Lookup_Channel_Metadata`, fans out in parallel through `ForEach_D2C_Feed` (with `batchCount` set to `4`), executes `Copy_Feed_To_Bronze_Parquet` to convert raw JSON into Snappy Parquet using parameterized datasets (`infra/adf/datasets/ds_raw_channel_source.json` and `infra/adf/datasets/ds_bronze_sink.json`, `28` lines each) and `infra/adf/linked_services/ls_adls_gen2.json` (`12` lines), and then enters `If_Trigger_Databricks_Job`—which fetches the Databricks PAT via Managed Service Identity (`Get_Databricks_PAT_From_KeyVault`) and triggers Databricks Free Edition via an ADF `WebActivity` (`Trigger_Databricks_Jobs_API`) calling `POST /api/2.1/jobs/run-now` directly rather than using a linked service. Separately, `infra/adf/linked_services/ls_databricks_offerpulse.json` (`14` lines) provides an optional `AzureDatabricks` MSI linked service template kept specifically for scaling up to paid Azure Databricks.
- In the live Azure workspace (`adf-offerpulse-2026`), Event Grid Storage Event Trigger `tr_on_new_landing_event` watches for `Blob created` events on the `landing` container under `shopify_web/events/` ending in `.jsonl`, automatically firing `pl_metadata_driven_d2c_ingest` whenever `offerpulse/cloud_sync.py` or `scripts/export_live_order.py` (`86` lines) lands files like `live_ORD-LIVE-E4A700.jsonl` or `my_live_order.jsonl`.

### 3.3 Databricks Free Edition & Dual-Target `dbt-databricks` (`databricks/`)

On Databricks Free Edition, I created Unity Catalog `offerpulse_dev` with schemas `landing`, `bronze`, `silver`, `raw`, `snapshots`, and `gold`, plus Volume `/Volumes/offerpulse_dev/landing/events`.

- **Notebooks:** `databricks/01_bronze_ingest_dlq.py` (`173` lines) reads JSON from the Volume in `PERMISSIVE` mode with `_corrupt_record`, separates technical DLQ records into `bronze.dlq`, flags policy breaches without dropping paid orders, and appends valid rows to `bronze.events`. `databricks/02_silver_sessionize_merge.py` (`135` lines) deduplicates by `event_id`, runs Delta Lake `merge` into `silver.events`, explodes `items` to compute SKU-level COGS against `raw.raw_products`, and executes `merge` into `raw.raw_orders` and `raw.raw_rto_updates` (updating an order's RTO row only when the incoming `rto_event_ts` is at least as recent as the target's `rto_event_ts`).
- **Asset Bundle vs. Live Workspace Job:** In `databricks/databricks.yml` (`37` lines), the Databricks Asset Bundle defines `offerpulse_lakehouse_job` (named `offerpulse_bronze_to_silver`) chaining `bronze_ingest_dlq` into `silver_sessionize_merge`. In my live Databricks Free Edition workspace, the deployed job that gets auto-triggered via the Jobs REST API (`POST /api/2.1/jobs/run-now`) is `offerpulse_ingest_job` (job ID `816208947231288`), which executed live runs `565442060132744`, `581056848488817`, `23224367537570`, and `856829857304731`.
- **Isolated `dbt-databricks` Verification:** As documented in `databricks/03_run_dbt_databricks_guide.md` (`44` lines), `dbt-duckdb` and `dbt-databricks` have conflicting `dbt-core` minor dependency pins on Windows, so I isolated `dbt-databricks` (`1.13.2` with `dbt-core 1.12.8`) inside `.venv-dbx`. Running the exact same `dbt_offerpulse` project against `offerpulse_dev` achieved `55` passes, `0` warnings, `0` errors, and `0` skipped out of `55` total checks in `121.59s` (`1` incremental model, `1` SCD2 snapshot, `9` table models, `8` view models, `36` data tests).

### 3.4 Apache Airflow & Docker Compose (`airflow/`, `docker-compose.yml`)

![Layer 04 Orchestration DAG, CI/CD, and 100x Scale-Up Blueprint](docs/arch/png/04_Orchestration_CI_ScaleUp.png)

In `docker-compose.yml` (`89` lines), the local orchestration stack runs `offerpulse`, `postgres:16-alpine`, `airflow-init`, `airflow-webserver`, and `airflow-scheduler` on `apache/airflow:2.10.4-python3.12` using `LocalExecutor` (with `AIRFLOW__API__AUTH_BACKENDS` configured for `basic_auth,session`, `AIRFLOW_CONN_FS_DEFAULT` pointing to the container root `/` via a URL-encoded filesystem extra `path` so `FileSensor` can resolve absolute container paths, and `OFFERPULSE_LANDING_PATH` and `OFFERPULSE_DATA_DIR` pointing to the landing file and shared data directory inside the container).

Inside `airflow/dags/offerpulse_e2e_dag.py` (`175` lines), `offerpulse_e2e_dag` runs `@hourly` with `max_active_runs` set to `1`, two retries with exponential backoff, and `_on_failure_alert`:

1. `wait_for_landing_batch`: A `FileSensor` in `reschedule` mode (with soft-fail enabled so scheduled runs still proceed cleanly when no manual landing drop arrived) watching `OFFERPULSE_LANDING_PATH`.
2. `ingest_contract_and_dlq`: Generates/ingests a micro-batch through `process_raw_batch`, syncs Delta into DuckDB via `sync_delta_to_duckdb`, writes the dbt profile, and pushes `batch_stats` to XCom.
3. `dlq_spike_guardrail`: Pulls `batch_stats` and fails the DAG immediately if the DLQ quarantine rate exceeds `15%` (`OFFERPULSE_DLQ_RATE_MAX`, `0.15`), catching broken storefront deploys or bot floods before they pollute Gold marts.
4. `dbt_quality_gated_marts`: A `TaskGroup` running `dbt_snapshot_scd2` (`dbt snapshot`), then `dbt_run_star_schema` (`dbt run`), then `dbt_test_hard_gate` (`dbt test`), supporting `--target` switched between `duckdb` and `databricks` via `DBT_TARGET`.
5. `refresh_thompson_bandit`: Queries `mart_offer_elasticity` and `mart_contextual_bandit_stats` and recomputes the Two-Stage Thompson Sampling policy via `compute_thompson_allocation`.

This DAG achieved `12/12` `success` runs in Airflow, including REST-triggered runs stamped with live order labels (`ORD-LIVE-51E0BB`, `ORD-LIVE-E4A700`, and `my_live_order.jsonl`).

---

## 4. The 8 Design & Code Evolutions (Why Every Piece Changed)

OfferPulse did not start out this clean. Nearly every sharp architectural boundary in the repo exists because a review, an edge case, or a subtle statistical bug exposed a flaw in an earlier draft. Here are the eight core evolutions and exactly why each one changed.

### Evolution 1: Technical DLQ (`bronze.dlq`) vs. Business Policy Anomalies (`mart_ops_anomalies`)

![Layer 01 Ingestion Contract and Technical DLQ vs Business Policy Anomalies](docs/arch/png/01_Ingestion_Contract_DLQ.png)

In my first draft, any order with a discount above `30%` went straight into `bronze.dlq`. During architectural review, I realized that was a serious financial bug: if a real shopper stacks a creator code on top of a promo and pays via Razorpay or COD, **dropping that order into a DLQ causes the warehouse to under-report revenue and discount bleed compared to Shopify and bank settlements**.

So in `offerpulse/contracts.py` (`214` lines), I split validation into two strictly separate paths—enforcing all `9` technical DLQ reason codes plus `UNKNOWN_SKU_PURCHASE`, while `databricks/01_bronze_ingest_dlq.py` (`173` lines) enforces the core PySpark Bronze DLQ subset (`SCHEMA_DRIFT`, `SCHEMA_VIOLATION`, `INVALID_EVENT_TYPE`, `INVALID_AMOUNT`, and `BOT_SPEED_ANOMALY`) alongside the offer-aware `B2G1` `33.4%` versus `30.0%` policy check and `is_unknown_sku` propagation:

- **Technical DLQ (`bronze.dlq`):** Reserved solely for structurally unprocessable or non-human events—`SCHEMA_DRIFT` (extra forbidden fields under Pydantic v2 or `_corrupt_record` in PySpark), `INVALID_EVENT_TYPE`, `SCHEMA_VIOLATION`, `INVALID_AMOUNT` (negative cart/price/discount or zero gross), `BAD_TIMESTAMP` (outside 2024–2030), `INCOMPLETE_PURCHASE`, `INVALID_RTO_UPDATE`, non-purchase `UNKNOWN_SKU` click noise, and `BOT_SPEED_ANOMALY` (any `offer_hover` event whose `dwell_ms` is under `50` milliseconds).
- **Business Policy Anomalies (`mart_ops_anomalies.sql`, `21` lines):** Real paid `purchase` orders that breach promo or catalog rules stay **inside** `bronze.events`, `silver.events`, and `fct_orders_net_margin`, stamped with `policy_breach_flag` set to true and `breach_reason` populated (`COUPON_STACK_BREACH` or `UNKNOWN_SKU_PURCHASE`). That way Finance P&L reconciles 100%, `mart_ops_anomalies` alerts merchandising/ops, and `mart_bandit_training_set` excludes those orders so exploits never warp the bandit's reward estimates.

Two edge cases forced immediate refinements to this contract:

- **The `B2G1` `33.3%` False Positive:** A customer buying three identical SKUs under `B2G1` legitimately gets one free—an effective discount of `33.33%`. Under a naive global `30%` cap (`MAX_ALLOWED_DISCOUNT_PCT` of `0.30`), all `28` legitimate 3-identical-item `B2G1` orders were getting flagged as coupon-stack breaches! I added `max_allowed_discount_pct` (`0.334` for `B2G1`, `0.30` for all other offers) in `offerpulse/catalog.py` (`388` lines), `OFFER_MAX_DISCOUNT_BY_ID` in `offerpulse/contracts.py`, and `allowed_discount_cap` in `databricks/01_bronze_ingest_dlq.py`, and updated `dbt_offerpulse/tests/assert_no_coupon_stack_breach.sql` (`13` lines) to compare `effective_discount_pct` against each offer's own `max_allowed_discount_pct` (excluding already-flagged `policy_breach_flag` rows). All `28` `B2G1` `33.3%` orders stayed legitimate.
- **Late-Arriving Unknown SKUs on Real Orders:** If a warehouse launches a new SKU before updating the product dimension, a real paid order arrives with an unknown SKU. In `offerpulse/pipeline.py` (`sync_delta_to_duckdb`), unknown SKUs on click events still go to `bronze.dlq` (`UNKNOWN_SKU`), but unknown SKUs on a `purchase` event trigger an inferred placeholder row in `raw.raw_products` with `is_unknown_sku` set to true and a `30%` fallback COGS ratio (`0.30` times `unit_price_inr`), while tagging the order with `UNKNOWN_SKU_PURCHASE` in `mart_ops_anomalies`.

### Evolution 2: Idempotent Silver Dedup & Late-Arriving COD/RTO Reconciliation (`fct_orders_net_margin`)

![Layer 02 Silver Dedup, Late-Arriving RTO Merge, and Hardened SCD2](docs/arch/png/02_Silver_Dedup_LateRTO_SCD2.png)

Webhook retries and delayed courier status callbacks are two classic D2C data engineering headaches. If a purchase webhook fires twice, naive `INSERT` doubles revenue. If a courier RTO webhook lands 72 hours after checkout, an append-only fact table misses it or a naive incremental filter drops it.

I solved this at three layers:

1. **Native Delta Lake `MERGE INTO` in Silver:** In `offerpulse/pipeline.py`, `process_raw_batch` deduplicates within the incoming micro-batch first (keeping the earliest record per `event_id`), then runs `DeltaTable.merge` matching target and source on `event_id` and inserting only unmatched rows. `databricks/02_silver_sessionize_merge.py` runs the identical PySpark Delta `merge` pattern on `silver.events`, `raw.raw_orders` (matching on `order_id`), and `raw.raw_rto_updates` (updating only when the incoming `rto_event_ts` is at least as recent as the target's `rto_event_ts`).
2. **Latest-Status Ranking in Staging (`stg_rto_updates.sql`, `25` lines):** Ranks `raw_rto_updates` partitioned by `order_id`, ordered by `rto_event_ts` descending and `event_id` descending, keeping rank 1 while explicitly carrying forward `ingested_at`.
3. **Processing-Time Watermark in Incremental Gold (`fct_orders_net_margin.sql`, `30` lines):** Materialized as `incremental` with `unique_key` set to `order_id`, `incremental_strategy` set to `merge`, and `on_schema_change` set to `sync_all_columns`. In incremental runs, it reprocesses any order whose `order_ts` is within the last 7 days **or** whose `order_id` appears in `stg_rto_updates` with an `ingested_at` within 1 hour of the table's maximum `last_reconciled_at`. Why watermark on **processing time (`ingested_at`)** instead of event time (`rto_event_ts`)? Because if a courier webhook system goes down for five days and backfills a week-old `rto_event_ts`, an event-time watermark would silently skip that backfill—whereas `ingested_at` guarantees it gets picked up on the next run! I also placed an explicit dbt `depends_on` comment referencing `stg_rto_updates` at the top of `fct_orders_net_margin.sql` so dbt recognizes the lineage edge inside the `is_incremental` block.

### Evolution 3: Hardening SCD Type 2 Offer Attribution (`dim_offer_scd2` & Cart-Lock PIT Anchor)

Promo rules change mid-campaign. If a merchandiser lowers `FLAT_200` from `₹200` off to `₹150` off or raises `min_cart_inr`, historical orders from last week must stay attributed to version 1 while new sessions attribute to version 2. Four subtleties came out of hardening SCD Type 2:

1. **Economic `check` Strategy Instead of Fragile Timestamps:** In `dbt_offerpulse/snapshots/dim_offer_scd2.sql` (`45` lines), I chose dbt's `check` strategy over `discount_pct`, `flat_off_inr`, `min_cart_inr`, `max_allowed_discount_pct`, `free_gift_cogs_inr`, `commission_rate`, and `is_active`, with `invalidate_hard_deletes` enabled. Even if a manual edit or API update forgets to bump `updated_at`, any economic change still closes the old row and opens a new version.
2. **Clamping Version 1 to `1970-01-01` (`stg_offer_scd2_clean.sql`, `38` lines):** When `dbt snapshot` runs for the first time, it stamps `dbt_valid_from` with the current wall-clock timestamp. Any historical session or backfill from the previous 10 days falls *before* that timestamp and fails a point-in-time (PIT) join, breaking `assert_no_orphan_offer_pit.sql` (`7` lines). In `stg_offer_scd2_clean.sql`, I rank versions per `offer_id` ordered by `dbt_valid_from` ascending and clamp version 1's `dbt_valid_from` to `1970-01-01 00:00:00`, guaranteeing zero orphan historical rows.
3. **Cart-Lock `session_start_ts` PIT Anchor Across Both Sessions and Orders:** Originally, sessions joined to SCD2 using `session_start_ts` while orders joined using `order_ts`. If a merchandiser tweaked an offer while a shopper had items in their bag, the session attributed to v1 and the order attributed to v2! Now both `int_offer_exposures_pit.sql` (`51` lines) and `int_orders_reconciled.sql` (`156` lines) join on the same `session_start_ts` cart-lock PIT anchor (`pit_anchor_ts`, falling back to `order_ts` only if an order lacks a session).
4. **Deterministic Tie-Breaking in Sessionization (`int_sessions.sql`, `117` lines):** Sessions are built with a 30-minute inactivity gap (`lag` over `customer_id` and `session_hint` ordered by `event_ts` and `event_id`). When picking the session's winning `offer_id` across funnel stages (`purchase`, then `checkout_start`, then `add_to_cart`, then `page_view`, then any event), I wrote a cross-DB `last_by_ts` macro in `dbt_offerpulse/macros/cross_db.sql` (`66` lines) wrapping DuckDB's `arg_max` and Databricks SQL's `max_by` so intra-stage offer toggles resolve deterministically to the last-touch offer.

### Evolution 4: Indian D2C Unit Economics (18% GST Strip, India GST 2.0 HSN 3305, & Prepaid PG RTO Burn)

![Layer 03 Gold Star Schema, Indian D2C Margin Waterfall, and Two-Stage Bandit](docs/arch/png/03_Gold_Margin_Timing_Bandit.png)

Generic e-commerce tutorials compute margin as price minus COGS minus discount. In India, that overstates contribution margin massively. In `dbt_offerpulse/models/intermediate/int_orders_reconciled.sql` (`156` lines) and `offerpulse/config.py` (`47` lines), I modeled the real Indian D2C rupee waterfall:

- **18% GST Strip:** Both net paid revenue (`gross_subtotal_inr` minus `discount_inr`) and customer shipping revenue (`₹59` when net paid is below the `₹699` free-shipping threshold) are GST-inclusive in India, so `int_orders_reconciled` divides both by `1.18` (`gst_divisor`) to isolate `net_paid_ex_gst_inr`, `ship_rev_ex_gst_inr`, and `gst_liability_inr` (`₹65,407` stripped on the seed `42` baseline).
- **India GST 2.0 (22 September 2025, HSN 3305) Catalog Readiness:** Because India cut GST on shampoos and hair cleansers under HSN 3305 from `18%` to `5%` on 22 September 2025, I added a per-SKU `gst_rate` field on `Product` in `offerpulse/catalog.py`—setting `0.05` on `MX-SHMP-200` (Gentle Cleansing Shampoo) and `MX-LVIN-150` (Featherlight Leave-In) and `0.18` on the remaining styling/finishing SKUs—and exposed `gst_rate` directly on `dim_product.sql` (`13` lines) alongside `is_unknown_sku`, while keeping the headline waterfall macro anchored cleanly to the `1.18` divisor (`gst_divisor`) documented in `dbt_project.yml` (`38` lines) and the UI (`18% GST Stripped`).
- **COD vs. Prepaid RTO Cash Burn:** When `is_rto` is true, a COD order burns `₹206` (`₹68` forward shipping + `₹32` COD handling + `₹78` reverse shipping + `₹28` damage write-off). Crucially, a **Prepaid RTO** does not cost `₹174`—it costs **`₹174` plus the non-refundable `2%` payment gateway MDR fee** (`prepaid_pg_fee_inr` computed on GST-inclusive collected cash) because Indian PGs generally keep their processing fee on refunds. Meanwhile, creator commissions (`commission_rate` multiplied by `net_paid_ex_gst_inr`) drop to `₹0` on RTO orders.

### Evolution 5: Cohort-Level 120-Hour Maturity Gate & Two-Stage Zero-Inflated Thompson Sampling

Two subtle statistical bugs nearly broke the bandit router before I fixed them in `dbt_offerpulse/models/marts/mart_bandit_training_set.sql` (`44` lines) and `offerpulse/bandit.py` (`213` lines):

1. **Fixing Selection Bias in the 120h Maturity Gate:** My first attempt filtered converted orders on `is_reward_mature` while letting *all* non-converted sessions (`converted` false) in immediately. Think about what that did: recent 0-hour-old sessions contributed non-conversions to the denominator while their converted siblings were held back for 120 hours, artificially crushing CVR on recent cohorts! I fixed `mart_bandit_training_set.sql` to apply the `120`-hour cutoff (`reward_maturity_hours`) at the **session cohort level** (`session_start_ts` at or before the maximum `session_start_ts` minus 120 hours), so both converted and non-converted sessions from the exact same mature time window enter together. It also drops `policy_breach_flag` and `is_unknown_sku` orders while `fct_orders_net_margin` keeps every single order for Finance P&L.
2. **Two-Stage Posterior Instead of Naive Normal-Normal:** Around `80%` to `84%` of storefront impressions result in zero margin (bounce/abandon), and COD RTOs create a sharp `-₹206` left tail. A single Normal-Normal bandit model fits that bimodal spike-and-slab poorly. In `offerpulse/bandit.py`, `_run_two_stage_group` models conversion probability `p` via a Beta-Binomial posterior (prior `alpha0` of `1.5`, `beta0` of `8.5`, roughly `15%` prior CVR) and conditional net margin given conversion via a Normal-Normal posterior (prior mean `₹360`, prior standard deviation `₹220`), draws `2,000` Monte Carlo samples (`n_mc_samples`), multiplies conversion probability `p` by conditional margin `m` per draw, picks the empirical win frequency (`argmax`), and enforces a `10%` `NO_DISCOUNT` holdout floor (`HOLDOUT_FLOOR_NO_DISCOUNT`) for continuous causal uplift measurement.
3. **Separating Observable Contextual Policy from Simulation-Only Oracle Benchmark:** In production, a storefront never knows whether an incoming shopper is secretly a `sure_thing` or a `bargain_hunter`. So `compute_thompson_allocation` strictly separates the **Deployable Contextual Policy**—which routes solely on observable pre-checkout `context_bucket` (`returning`, `new_instant`, `new_comparing`, `new_hesitating`) from `mart_contextual_bandit_stats.sql` (`15` lines)—from the **Oracle Upper Bound**, which uses hidden `segment_truth` from `mart_offer_elasticity.sql` (`82` lines) purely to prove Bayesian ground-truth recovery inside the simulator. (`tests/test_bandit.py`, `66` lines, verifies `4/4` segment recovery and `₹0` regret at `6,000` samples per arm.)

### Evolution 6: Decision-Latency `Timing Lab` (Mobile Viewport Split, `p50`/`p90`, & Bot Quarantine)

Early clickstream metrics used `avg` on dwell time and labeled everything a "hover." Two realities forced a redesign:

- **Tail Outliers vs. Medians:** One shopper leaving a browser tab open for 10 minutes destroys `mean`. In `frontend/src/components/StorefrontLab.tsx` (`446` lines), the real `performance.now` hover stopwatch pauses/ignores hidden tabs via `document.visibilityState` and ignores sub-`50ms` accidental cursor fly-bys. In `dbt_offerpulse/models/marts/mart_offer_timing.sql` (`24` lines), I compute `p50` and `p90` quantiles using the cross-DB `approx_quantile` macro (`quantile_cont` in DuckDB, `percentile_approx` in Databricks SQL).
- **85% Mobile Traffic Reality:** Mouse hover does not exist on phones, and roughly `85%` of Indian D2C traffic is mobile. In `offerpulse/simulator.py` (`530` lines) and `int_sessions.sql`, I explicitly split `interaction_mode` into `mobile_viewport` dwell (`3,150` events, `85%`) vs. `desktop_hover` (`540` events, `15%`), plus `offer_toggle` events, and feed total dwell into `hesitation_bucket` (`no_hover`, `instant_lt3s`, `comparing_3_10s`, `hesitating_gt10s`). Meanwhile, any incoming `offer_hover` with `dwell_ms` under `50` milliseconds is quarantined to `bronze.dlq` as `BOT_SPEED_ANOMALY` and enforced by `dbt_offerpulse/tests/assert_human_hover_dwell.sql` (`10` lines).

### Evolution 7: UI Cleanup (`e7f6d64`, `75edcc6`) & Dual-Engine Rationale

Looking at the UI right before final v1.3 wrap-up, the top of the screen had a noisy synthetic-data warning banner and a proof strip pushing the actual analytics below the fold, plus a 6th `dbt & Stack` tab (`DbtLineageHub.tsx`, `258` lines) that felt like a developer README pasted inside an internal Growth OS.

In commits `e7f6d64` and `75edcc6`, I removed the top synthetic banner and proof strip (moving the honest synthetic/non-affiliation disclosure cleanly into the footer of `frontend/src/App.tsx`, `239` lines), removed the 6th `dbt & Stack` tab from the navigation bar while keeping `/api/lineage` and `/api/stack-artifacts` alive for inspection, and added `.no-scrollbar` in `frontend/src/index.css` (`49` lines) so narrow viewports scroll cleanly without ugly scrollbars. That left five crisp internal-OS tabs: `Elasticity OS`, `Storefront Lab`, `Timing Lab`, `Margin & RTO`, and `DLQ & SCD2`.

And why keep the dual-engine design (`delta-rs` + DuckDB alongside Databricks + ADF + Airflow)? Because a hiring manager clicking `https://offerpulse.onrender.com/` should be able to place a live order, trigger a 64-hour late COD RTO, inject a coupon-stack exploit, or mutate an SCD2 offer in real time with zero cloud cold-start latency—while the exact same contracts, `MERGE INTO` logic, and `dbt_offerpulse` SQL run unmodified on Databricks Unity Catalog (`offerpulse_dev`), Azure Data Factory, and Apache Airflow.

### Evolution 8: Verified Seed `42` Baseline Metrics (Single Reconciled Run)

Every metric I quote in the walkthrough comes from the single deterministic seed `42` baseline in `OFFERPULSE_SYSTEM_DESIGN.md` (`418` lines), cross-checked directly with the `reconciliation` CTE in `offerpulse/store.py`:

- **Cohort Reconciliation:** `1,804` total sessions = `923` immature cohort (sessions starting within the last `120` hours, including `4` recent `42.9%` chaos stacked orders) + `0` mature breach + `881` clean mature training set (`mart_bandit_training_set`). Similarly, `362` total orders = `184` immature + `0` mature breach + `178` training orders.
- **Overall P&L:** `1,804` sessions (`1,800` hover-tracked + `4` `no_hover` stacked chaos orders), `362` orders, `20.07%` CVR, `₹506,333` gross revenue, `₹78,321` discounts, `₹428,012` net paid, `₹65,407` 18% GST stripped, **`₹139,558` realized net contribution margin**, `32.32%` COD share, `7.73%` RTO rate, `₹5,696` RTO burn, `32.32%` D30 repeat, `₹1,399` AOV, `₹45,953` Oracle bleed proxy, `4` policy breach orders in `mart_ops_anomalies`, and `55` technical DLQ rows in `bronze.dlq` (`INVALID_AMOUNT`: `43`, `UNKNOWN_SKU`: `6`, `SCHEMA_DRIFT`: `3`, `BOT_SPEED_ANOMALY`: `3`).
- **Mature Offer Leaderboard (`mart_offer_elasticity`):**
  - `B2G1`: `146` impressions, `36` orders, `24.7%` CVR, **`₹131.6/imp`** (highest margin), `8.3%` RTO, `19.4%` D30 repeat.
  - `PCT_15`: `172` impressions, `42` orders, `24.4%` CVR, `₹82.4/imp`, `2.4%` RTO, `16.7%` D30 repeat.
  - `FLAT_200`: `137` impressions, `24` orders, `17.5%` CVR, `₹69.7/imp`, `8.3%` RTO, `29.2%` D30 repeat.
  - `FREE_MINI`: `128` impressions, `22` orders, `17.2%` CVR, `₹63.5/imp`, `13.6%` RTO, `27.3%` D30 repeat.
  - `NO_DISCOUNT`: `150` impressions, `14` orders, `9.3%` CVR, `₹55.0/imp`, `14.3%` RTO, `35.7%` D30 repeat.
  - `CREATOR_25` (the CVR Trap): `148` impressions, `40` orders, **`27.0%` CVR** (highest CVR!), **`₹48.9/imp` (worst margin)**, **`15.0%` RTO**, `47.5%` D30 repeat.
- **Bandit Router Readout:** Deployable Contextual Policy maps `returning` to `B2G1`, `new_instant` to `B2G1`, `new_comparing` to `CREATOR_25`, and `new_hesitating` to `B2G1`. Oracle Benchmark achieves `2/4` exact segment matches at `881` mature sessions with `avg_regret` of `₹18.10/imp` versus naive CVR's `₹135.85/imp`—saving **`₹117,750` per 1,000 impressions**.
- **Timing Lab Readout:** `1,800` hover-tracked sessions (`3,150` `mobile_viewport` vs. `540` `desktop_hover` events), `p50` dwell `16.2s` (`p90` `52.6s`), `p50` hover-to-bag `23.0s`, `p50` bag-to-checkout `44.0s`, `p50` hover-to-order `78.0s` (`p90` `210.1s`). Segment medians clearly separate intent: `sure_thing` `1.6s` (`3.9%` RTO), `routine_loyalist` `5.0s` (`5.7%` RTO), `persuadable` `21.6s` (`6.0%` RTO), and `bargain_hunter` `49.9s` (`34.3%` RTO). Hesitation buckets prove the margin drop-off: `instant_lt3s` (`510` sessions, `32.5%` CVR, `3.6%` RTO, `₹168.4/imp`), `comparing_3_10s` (`269`, `21.9%` CVR, `6.8%` RTO, `₹67.2/imp`), `hesitating_gt10s` (`1,021`, `13.0%` CVR, `13.5%` RTO, `₹34.5/imp`), and `no_hover` (`4` chaos stacked orders, `100.0%` CVR, `0.0%` RTO, `₹102.1/imp`).

---

## 5. Verified Live Infrastructure & Session Evidence Summary

When I talk through the deployed system on camera, I keep committed repo state, local workspace files, and live cloud run IDs strictly accurate:

- **Committed GitHub Repo & CI (`main` at `5ea5b85`):** `https://github.com/shuraazure/offerpulse`, live public OS at `https://offerpulse.onrender.com/`, `.github/workflows/ci.yml` (`39` lines) running `ruff` (`0` errors via `make lint`), `pytest` (`16/16` passed across `tests/test_api.py` [`50` lines], `tests/test_bandit.py` [`66` lines], `tests/test_cloud_sync.py` [`81` lines], `tests/test_contracts.py` [`166` lines], and `tests/test_pipeline_and_rto.py` [`58` lines] via `make test`), `dbt` (`36/36` tests, `55/55` total nodes), and Node `22` Vite `npm run build`—with CI run `51834883605` green (`4/4` consecutive green runs on `main`).
- **Local Untracked Demo Artifact:** `data/my_live_order.jsonl` (gitignored under `data/`, holding a captured live order `ORD-LIVE-25BFBB` from batch `batch_20261224_184025_c679ec` generated via `scripts/export_live_order.py`).
- **Live Cloud & Orchestration Runs:**
  - **Azure Data Factory:** `rg-offerpulse` -> `stofferpulse2026` -> `adf-offerpulse-2026` -> `pl_metadata_driven_d2c_ingest` auto-triggered live by Event Grid trigger `tr_on_new_landing_event` when `live_ORD-LIVE-E4A700.jsonl` / `my_live_order.jsonl` landed in `landing/shopify_web/events/`.
  - **Databricks Free Edition:** `offerpulse_dev` Unity Catalog + `offerpulse_ingest_job` (`816208947231288`) auto-triggered live via Files API + Jobs API (`job_run_id` values `565442060132744`, `581056848488817`, `23224367537570`, `856829857304731`), plus `dbt-databricks` `1.13.2` in `.venv-dbx` passing `55/55` in `121.59s`.
  - **Apache Airflow `2.10.4`:** `offerpulse_e2e_dag` (`LocalExecutor` + Postgres 16) with `12/12` `success` runs, including REST-triggered runs stamped with `storefront_lab` and live order labels (`ORD-LIVE-51E0BB`, `ORD-LIVE-E4A700`, `my_live_order.jsonl`).

---

## 6. The 6-Cue Recorded Video Walkthrough Flow

This is the exact 6-cue pacing I follow in the recorded demo so the viewer sees the business problem first, watches a real clickstream event propagate through the local and cloud pipelines, and verifies every quality gate before closing.

### Cue 1 — `Elasticity OS`: Hook With the CVR Trap & Two-Stage Bandit (`frontend/src/components/ElasticityCommand.tsx`)
I open directly on the `Elasticity OS` tab (`491` lines)—no clutter, no synthetic banner blocking the top fold. I immediately call out the core P&L paradox: `₹506,333` gross revenue across `1,804` sessions nets out to `₹139,558` realized contribution margin after `₹78,321` discounts, `₹65,407` 18% GST stripped, and `₹5,696` RTO burn. Looking at the CVR Trap chart, `CREATOR_25` tops the conversion chart at `27.0%` CVR—yet produces the **worst margin in the catalog (`₹48.9/imp`)** because of its `25%` discount, `10%` creator commission, and `15.0%` RTO rate. Meanwhile, `B2G1` delivers **`₹131.6/imp`** (`2.7x` better). I toggle the Two-Stage Zero-Inflated Thompson Sampling router between **`Contextual (No Leakage)`** (production routing on `returning`, `new_instant`, `new_comparing`, and `new_hesitating` with a `10%` `NO_DISCOUNT` holdout) and **`Oracle Upper Bound`** (`₹18.10/imp` regret vs. naive CVR's `₹135.85/imp`, saving `₹117,750` per 1,000 impressions), then scan the Segment × Offer Elasticity Matrix.

### Cue 2 — `Storefront Lab`: Live Telemetry Stopwatch & 1-Click Cloud Auto-Trigger (`frontend/src/components/StorefrontLab.tsx`)
I switch to `Storefront Lab` (`446` lines) to generate a real order in the browser. While hovering over offer badges (`B2G1`, `CREATOR_25`, `FLAT_200`) and toggling promos, the UI tracks real `performance.now` dwell (`dwell_ms` at or above `50ms`, ignoring hidden tabs) and `offer_toggle` transitions. I add haircare SKUs (`ProductCardArt.tsx`, `106` lines), optionally toggle `Simulate Late COD RTO (+64h)` or `Inject Coupon-Stack Exploit (+25%)`, and click **Place Live Order → Fire Pipeline** (`POST /api/storefront/checkout`). Immediately, the local stack executes Pydantic contract validation, `delta-rs` `DeltaTable.merge` on `event_id`, DuckDB sync, and a full `dbt build` (`36/36` tests), while `offerpulse/cloud_sync.py` simultaneously pushes the live JSONL event to Databricks Volumes + Jobs API, ADLS Gen2 (triggering ADF Event Grid), and the Airflow REST API.

### Cue 3 — `Timing Lab` & `Margin & RTO`: Latency Fingerprints & Day-0 vs. Post-RTO Flip
Next, I walk through `Timing Lab` (`DecisionTiming.tsx`, `273` lines) and `Margin & RTO` (`MarginRtoWaterfall.tsx`, `185` lines). In `Timing Lab`, I highlight the `85%` `mobile_viewport` vs. `15%` `desktop_hover` split, show why `p50` (`16.2s` dwell, `78.0s` hover-to-order) and `p90` (`52.6s` dwell, `210.1s` hover-to-order) replace naive `mean`, and point out the hesitation gradient from `instant_lt3s` (`₹168.4/imp`, `3.6%` RTO) down to `hesitating_gt10s` (`₹34.5/imp`, `13.5%` RTO) plus my freshly recorded browser telemetry row at the bottom. In `Margin & RTO`, I show the per-order Indian D2C waterfall—calling out the `18%` GST strip, the `₹206` pure cash burn on COD RTOs, and the `₹174` plus non-refundable `2%` PG MDR fee on Prepaid RTOs—and demonstrate how the Day-0 pre-RTO profit bar flips negative once late courier webhooks reconcile via `fct_orders_net_margin`.

### Cue 4 — `DLQ & SCD2`: Chaos Lab Isolation & Live SCD Type 2 Offer Mutation (`frontend/src/components/PipelineDlqWatchdog.tsx`)
In `DLQ & SCD2` (`321` lines), I fire live chaos payloads from the 6-button Chaos Lab (`duplicate_retry`, `coupon_stack`, `schema_drift`, `negative_price`, `bot_speed`, `late_rto`). I show `bronze.dlq` catching `schema_drift`, `negative_price` (`INVALID_AMOUNT`), and sub-`50ms` `bot_speed` (`BOT_SPEED_ANOMALY`) with the inspectable raw JSON payload modal, while a `coupon_stack` exploit stays in `fct_orders_net_margin` for Finance reconciliation, surfaces in `mart_ops_anomalies`, and gets excluded from `mart_bandit_training_set`. Then I edit an offer right inside the SCD2 Offer Editor (`POST /api/offers/{offer_id}`), running `dbt snapshot` to close version 1 and open version 2 in `snapshots.dim_offer_scd2` while proving via `stg_offer_scd2_clean` and the `session_start_ts` cart-lock PIT anchor that zero historical sessions or orders break attribution.

### Cue 5 — The Three Auto-Triggered Cloud & Orchestration Tabs Side-by-Side
Here I switch browser tabs straight into the three cloud/orchestration systems triggered live by Cue 2's checkout:
- **Azure Data Factory (`adf-offerpulse-2026`):** Show Event Grid trigger `tr_on_new_landing_event` firing `pl_metadata_driven_d2c_ingest` from `stofferpulse2026`'s `landing/shopify_web/events/` container into Bronze Parquet (`offerpulse-lakehouse`).
- **Databricks Free Edition (`offerpulse_dev`):** Show the landed JSONL file inside `/Volumes/offerpulse_dev/landing/events`, the REST-triggered `offerpulse_ingest_job` (`816208947231288`) run completing `01_bronze_ingest_dlq.py` -> `02_silver_sessionize_merge.py` in Unity Catalog, and the verified `55/55 PASS` `dbt-databricks` run (`121.59s`).
- **Apache Airflow (`offerpulse_e2e_dag`):** Show the `12/12` green DAG grid in Airflow `2.10.4` (`LocalExecutor` + Postgres 16), including the REST-triggered run stamped with the live order label (`ORD-LIVE-51E0BB` / `ORD-LIVE-E4A700`), walking through `wait_for_landing_batch` -> `ingest_contract_and_dlq` -> `dlq_spike_guardrail` -> `dbt_quality_gated_marts` -> `refresh_thompson_bandit`.

### Cue 6 — Public Live URL & GitHub Actions CI Close
To close, I show the public Render app (`https://offerpulse.onrender.com/`) running safely with `offerpulse/cloud_sync.py` disabled (zero cloud secrets on a public endpoint) and switch to `https://github.com/shuraazure/offerpulse` (`main` at `5ea5b85`), showing CI run `51834883605` green (`4/4` consecutive green runs on `main`: `ruff` `0` errors, `16/16` pytest passed, `36/36` dbt quality tests passed, and Node `22` Vite frontend build green).
