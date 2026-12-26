# OfferPulse — D2C Discount Elasticity, True Net Margin & Promo Watchdog

> **Stop optimizing promos for vanity CVR. Optimize for real rupee contribution margin.**
> **Live App:** [offerpulse.onrender.com](https://offerpulse.onrender.com/) · **CI:** [GitHub Actions](https://github.com/shuraazure/offerpulse/actions) · **System Design:** [OFFERPULSE_SYSTEM_DESIGN.md](OFFERPULSE_SYSTEM_DESIGN.md) · **Video Flow Guide:** [OFFERPULSE_VIDEO_GUIDE.md](OFFERPULSE_VIDEO_GUIDE.md)
> **PDFs:** [Project Achievements & Screenshots (4p)](docs/OfferPulse_Project_Achievements_and_Screenshots.pdf) · [Layer Architecture & dbt Guardrails (6p)](docs/OfferPulse_Layer_Architecture_and_dbt_Guardrails.pdf)

An end-to-end marketing data engineering platform built for Indian D2C haircare unit economics (**flat % off vs ₹200 off vs Free Mini gift vs B2G1 vs Creator 25% code**). Designed around **ADF + Databricks (PySpark + Delta Lake) + dbt (dual-target) + Apache Airflow**, with a live zero-cost interactive **React + FastAPI + DuckDB/Delta** web console where anyone can shop, trigger chaos events, mutate SCD Type 2 offers, and inspect live margin/RTO impacts in real time.

> *Transparency note:* Data comes from a realistic **synthetic clickstream simulator** (independent portfolio concept, not affiliated with Moxie Beauty). Hidden customer segments (`persuadable`, `sure_thing`, `bargain_hunter`, `routine_loyalist`) are intentionally modeled so OfferPulse can **prove Thompson Sampling recovers the true ground-truth optimal offer** instead of chasing fake CVR.

---

## Architecture

```mermaid
flowchart LR
    subgraph Ingest["Ingestion"]
        A["Storefront Lab & Traffic Simulator<br/>(Live Demo Mode)"]
        B["ADF + Event Grid (adf-offerpulse-2026)<br/>+ Opt-in REST Hooks (cloud_sync.py)"]
    end

    subgraph Lake["Medallion Lakehouse (Delta Lake)"]
        C["Pydantic / PySpark Schema Gate"]
        D["bronze.events (Delta)"]
        E["bronze.dlq (Technical Quarantine)<br/>Drift · Bot &lt;50ms · Bad Types"]
        F["silver.events (Idempotent Dedup)<br/>+ Late COD/RTO Updates"]
    end

    subgraph Transform["dbt (Dual-Target: DuckDB + Databricks SQL)"]
        G["dim_offer_scd2<br/>(SCD Type 2 Snapshot)"]
        H["int_sessions (30m) +<br/>Point-in-Time Join +<br/>True Margin Waterfall"]
        I["Gold Star Schema &<br/>mart_offer_elasticity"]
        J["dbt test Quality Gate<br/>(Cap · Orphan PIT · Unique IDs)"]
    end

    subgraph Serve["Decisioning & OS Console"]
        K["Two-Stage Bandit Router<br/>(120h Cohort Gate · 10% Holdout)"]
        L["FastAPI + React/Tailwind UI<br/>(5 Tabs: Elasticity · Storefront · Timing · Margin · DLQ/SCD2)"]
    end

    A --> C
    B -. "Same schema contract" .-> C
    C -->|valid| D
    C -->|bad / bot| E
    D -->|"MERGE on event_id"| F
    F --> G --> H --> I --> J --> K --> L
```

![OfferPulse v1.3 Master Architecture](docs/arch/png/OfferPulse_Architecture.png)

## Live UI Showcase

**Elasticity OS — Executive KPIs & The CVR Trap (`CREATOR_25`: 27.0% CVR / ₹48.9/imp vs. `B2G1`: ₹131.6/imp):**

![Elasticity OS Hero and CVR Trap](docs/screenshots/01_Elasticity_OS_Hero_and_CVR_Trap.png)

**Deployable Contextual Bandit (Zero Leakage, 10% Holdout) & Segment × Offer Margin/Imp Matrix:**

![Contextual Bandit and Margin Matrix](docs/screenshots/02_Contextual_Bandit_and_Margin_Matrix.png)

**Oracle Upper Bound Benchmark (Simulation-Only Ground-Truth Recovery):**

![Oracle Upper Bound Bandit](docs/screenshots/06_Oracle_Upper_Bound_Bandit.png)

| CVR % Matrix | RTO % Matrix | D30 Repeat % Matrix |
|---|---|---|
| ![CVR Matrix](docs/screenshots/03_Elasticity_Matrix_CVR.png) | ![RTO Matrix](docs/screenshots/04_Elasticity_Matrix_RTO.png) | ![D30 Repeat Matrix](docs/screenshots/05_Elasticity_Matrix_D30_Repeat.png) |

## 4 Hard Data-Engineering Problems Solved

1. **Discount Behavior & Two-Stage Contextual Bandit** — Splits **Beta-Binomial CVR × Conditional Net Margin** (post-18% GST, post-RTO), gated by a **120h RTO maturity gate** (`mart_bandit_training_set`), explicitly separating the **zero-leakage Contextual Policy** from the **Oracle (`segment_truth`) Benchmark**.
2. **Decision-Latency & Hover/Dwell Telemetry (`Timing Lab`)** — Tracks `offer_hover` (`dwell_ms`), `offer_toggle`, `add_to_cart`, `checkout_start`, and `purchase` across `desktop_hover` and `mobile_viewport` dwell. Computes cross-DB `p50`/`p90` percentiles in `mart_offer_timing`.
3. **Late-Arriving COD / RTO Margin Reconciliation (Incremental Merge)** — Courier webhooks arrive **36–120 hours post-checkout**. `fct_orders_net_margin` runs as an **incremental `merge` model** with a 7-day rolling watermark + fresh RTO lookup, stripping **18% GST** and modeling **₹206 COD RTO** + **₹174 + 2% non-refundable PG fee Prepaid RTO**.
4. **Technical DLQ vs. Policy Anomalies & SCD Type 2 Watchdog** — Structurally invalid events & `<50ms` bot scrapers hit `bronze.dlq`; real `>30%` stacked-coupon & unknown-SKU orders stay **in Finance P&L** flagged to `mart_ops_anomalies` and excluded from bandit training. Native **`delta-rs` `DeltaTable.merge()`** eliminates O(N) Python RAM dedup; `strategy='check'` SCD2 + `1970-01-01` clamp + cart-lock PIT anchor keep attribution rock-solid.

### Cross-Platform Commands
See [Makefile](Makefile) (`make install`, `make dev`, `make test`, `make lint`, `make build`, `make up-airflow`, `make diagrams`). `ruff`: 0 errors · `pytest`: **16/16 passing** · `dbt build`: **36/36 tests passing on DuckDB** (full load & incremental merge) and **`55/55 PASS` (18 models, 1 SCD2 snapshot, 36 tests) verified on Databricks Free Edition Unity Catalog** · **Airflow:** `12/12` DAG runs green (incl. REST auto-triggered runs)!

---

## Honest Two-Mode Stack Map (What Runs Where)

| Layer | Live Public Demo (`\$0`, always clickable) | Full Stack Artifacts (Included in Repo) |
|---|---|---|
| **Ingestion** | Live FastAPI storefront & simulator (`cloud_sync.py` opt-in REST disabled on Render) | `infra/adf/` metadata-driven ADF pipeline deployed & Event-Grid triggered on Azure (`adf-offerpulse-2026` + ADLS Gen2 `stofferpulse2026`) |
| **Lakehouse (Bronze → Silver)** | Python + **`deltalake`** (real `_delta_log/` ACID tables) | `databricks/01_bronze_ingest_dlq.py`, `02_silver_sessionize_merge.py`, `databricks.yml` (run & verified on Databricks Free Edition Unity Catalog `offerpulse_dev`) |
| **Warehouse & SQL** | **DuckDB** embedded OLAP | **Databricks Free Edition** Serverless SQL Warehouse + Unity Catalog (`dbt build --target databricks`: **`55/55 PASS`**) |
| **Transforms, SCD2 & Tests** | **`dbt-core` + `dbt-duckdb`** (`snapshot` / `run` / `test`) | Same SQL models run via `dbt-databricks` using `macros/cross_db.sql` |
| **Orchestration** | In-app pipeline triggers & `raw.pipeline_runs` | `airflow/dags/offerpulse_e2e_dag.py` (`docker compose --profile airflow up`, REST API auto-trigger enabled, **`12/12` green runs**) |
| **CI/CD** | GitHub Actions (`.github/workflows/ci.yml`) | `ruff` + `pytest` + `dbt build` + `npm run build` |

---

## Quick Start (Local Windows / macOS / Linux)

```bash
# 1. Python environment
python -m venv .venv
.venv\Scripts\activate   # or: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# 2. Build React UI
cd frontend
npm install
npm run build
cd ..

# 3. Run single-URL app (auto-seeds Delta Lake + DuckDB + dbt on first boot!)
uvicorn offerpulse.api:app --reload --port 8000
# Open http://localhost:8000
```

### Run Tests & Verify Full Pipeline
```bash
pytest -v
ruff check offerpulse tests scripts airflow
```

### Run With Apache Airflow (Docker)
```bash
docker compose --profile airflow up --build
# App:     http://localhost:8000
# Airflow: http://localhost:8080  (admin / admin)
```

### Run on Databricks Free Edition
Follow the 5-step guide in [databricks/03_run_dbt_databricks_guide.md](databricks/03_run_dbt_databricks_guide.md).

---

## Scale-Up Path (100× Traffic Swap Table)

| Current Demo Choice | At 100× Production Scale |
|---|---|
| FastAPI ingest (+ opt-in REST push to ADLS/Databricks/Airflow) | Kafka / Azure Event Hubs + Databricks Auto Loader (`cloudFiles`) |
| Local Delta Lake (`delta-rs` native `MERGE`) | ADLS Gen2 / S3 + Unity Catalog Managed Delta Tables |
| DuckDB serving (instant interactive sandbox) | Databricks SQL Warehouse / ClickHouse (BI) + Redis / Postgres (sub-50ms storefront serving) |
| Hourly Airflow Docker (`LocalExecutor`) | Managed Airflow (MWAA / Astronomer) / Databricks Workflows |
| Batch two-stage Beta-Binomial × Normal bandit (`120h` cohort gate) | Online feature store (Redis / Feast) + real-time contextual LinUCB / Two-Stage Thompson API (w/ delayed-RTO imputation) |
| Batched checkout timing `POST` | `navigator.sendBeacon` + CDN collector + WAF |
