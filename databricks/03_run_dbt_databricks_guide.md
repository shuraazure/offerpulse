# Running `OfferPulse` on Databricks Free Edition (Dual-Target Setup)

The **exact same `dbt_offerpulse/` SQL models, SCD Type 2 snapshot, and tests** run on both:
- **DuckDB** (powers the live public zero-cost interactive demo & GitHub Actions CI), and
- **Databricks Free Edition** (Unity Catalog + Serverless Starter SQL Warehouse).

## 5-Step Setup

1. **Create a Unity Catalog & Volume in Databricks Free Edition**
   - Catalog: `offerpulse_dev`
   - Schemas: `landing`, `bronze`, `silver`, `raw`, `snapshots`, `gold`
   - Volume: `/Volumes/offerpulse_dev/landing/events`

2. **Upload generated JSON events (or run the simulator export)**
   ```powershell
   c:\Moxie\.venv\Scripts\python.exe -c "import json; from offerpulse.catalog import default_offers; from offerpulse.simulator import generate_batch_events; evs=generate_batch_events(600, default_offers(), seed=42); open('data/sample_events.jsonl','w').write('\n'.join(json.dumps(e) for e in evs))"
   ```
   Upload `data/sample_events.jsonl` to `/Volumes/offerpulse_dev/landing/events/`.

3. **Import & run the PySpark Delta notebooks**
   - Import `databricks/01_bronze_ingest_dlq.py` and `databricks/02_silver_sessionize_merge.py`
   - Run `01` → `02` (populates `bronze.events`, `bronze.dlq`, `silver.events`, and `raw.*` Delta tables)
   - *Note:* Also seed `raw.raw_products`, `raw.raw_creators`, and `raw.raw_offers` once via CSV/DataFrame upload from `offerpulse/catalog.py`.

4. **Configure `dbt-databricks` using your Serverless Starter Warehouse**
   - Copy `dbt_offerpulse/profiles.yml.example` → `~/.dbt/profiles.yml`
   - Set environment variables:
     ```powershell
     $env:DATABRICKS_HOST="dbc-xxxx.cloud.databricks.com"
     $env:DATABRICKS_HTTP_PATH="/sql/1.0/warehouses/<warehouse-id>"
     $env:DATABRICKS_TOKEN="<personal-access-token>"
     $env:DATABRICKS_CATALOG="offerpulse_dev"
     $env:OFFERPULSE_RAW_SCHEMA="raw"
     ```
   - Install adapter: `pip install dbt-databricks` *(Tip: use a separate virtualenv like `.venv-dbx` so `dbt-databricks` and `dbt-duckdb` dependency pins never conflict!)*

5. **Run the exact same dbt build on Databricks**
   ```powershell
   cd dbt_offerpulse
   dbt debug --target databricks
   dbt build --target databricks   # verified 55/55 PASS on offerpulse_dev!
   ```

> **Security note:** Never commit your Databricks PAT token or expose it inside a public live web app — keep the public demo self-contained on DuckDB/Delta Lake.
