# Azure Data Factory (ADF) — Live Deployment & Recording Guide

This guide walks you through **actually deploying `OfferPulse`'s metadata-driven ADF pipeline on Azure** so you can run it live and record the execution in Azure Data Factory Studio.

> **Azure Databricks vs. Databricks Free Edition:**
> - **If you use Azure Databricks** (inside your Azure subscription / \$200 free trial): ADF's native `DatabricksNotebook` activity works directly with `ls_databricks_offerpulse.json`.
> - **If you use Databricks Free Edition (`login.databricks.com`, serverless):** ADF's native `AzureDatabricks` linked service won't connect because Free Edition isn't hosted inside Azure. Instead, our pipeline's `If_Trigger_Databricks_Job` uses an **ADF `Web` Activity** calling Databricks Jobs REST API (with PAT fetched from Azure Key Vault via Managed Identity):
>   - Method: `POST`
>   - URL: `https://<your-host>.cloud.databricks.com/api/2.1/jobs/run-now`
>   - Header: `Authorization: Bearer <PAT-from-Azure-Key-Vault>`
>   - Body: `{"job_id": <your-job-id>}`

---

## Step 1 — Create Resource Group & ADLS Gen2 Storage Account (~3 min)
1. Sign in at **https://portal.azure.com**.
2. Create **Resource Group**: `rg-offerpulse` (Region: `Central India` or `East US`).
3. Create **Storage Account**:
   - Name: `stofferpulse<unique>` (e.g. `stofferpulse2026`)
   - **Advanced tab → Enable hierarchical namespace** ✅ *(this makes it ADLS Gen2!)*
   - Redundancy: `LRS`
4. Open the storage account → **Containers** → create **3 containers**:
   - `config`
   - `landing`
   - `offerpulse-lakehouse`

## Step 2 — Upload Your Sample Files (~2 min)
From `c:\Moxie\data\` (already generated for you):
1. Upload `infra/adf/config_sample_metadata.json` → container **`config`**, folder **`offerpulse/`**
2. Upload `data/sample_events.jsonl` → container **`landing`**, folder **`shopify_web/events/events_20261224.jsonl`**
3. Upload `data/rto_sample.jsonl` → container **`landing`**, folder **`shiprocket/rto_updates/rto_20261224.jsonl`**
4. Upload `data/raw_offers.jsonl` → container **`landing`**, folder **`merchandising/offers/offers_snapshot_20261224.json`**
*(Tip: For a quick clean recording, edit `config/offerpulse/config_sample_metadata.json` to keep just the feeds you uploaded so every `ForEach` branch succeeds green!)*

## Step 3 — Create Azure Data Factory & Wire Linked Services (~4 min)
1. Azure Portal → **Create a resource → Data Factory** → name `adf-offerpulse-<unique>`, RG `rg-offerpulse`, same region.
2. Open **Azure Data Factory Studio → Manage → Linked services → + New**:
   - Choose **Azure Data Lake Storage Gen2** → name **`ls_adls_gen2_offerpulse`**
   - Auth: **System-assigned managed identity**
   - Storage account: `stofferpulse<unique>`
   - **Grant RBAC:** On `stofferpulse<unique>` → **Access Control (IAM) → Add role assignment → Storage Blob Data Contributor** → assign to Managed Identity **`adf-offerpulse-<unique>`**!
   - Click **Test connection** → ✅ Green!

## Step 4 — Build / Import Datasets & Pipeline (~5 min)
1. In **Author → Datasets**, import (JSON `{}` icon → paste):
   - [ds_raw_channel_source.json](datasets/ds_raw_channel_source.json)
   - [ds_bronze_sink.json](datasets/ds_bronze_sink.json)
2. In **Author → Pipelines**, create **`pl_metadata_driven_d2c_ingest`** and paste [pl_metadata_driven_d2c_ingest.json](pipelines/pl_metadata_driven_d2c_ingest.json).
3. Update the final activity for whichever Databricks you're using:
   - **Azure Databricks:** configure `ls_databricks_offerpulse` linked service (Managed Identity or PAT).
   - **Databricks Free Edition:** supply `databricksJobId` + `keyVaultUrl` parameters so `If_Trigger_Databricks_Job` fetches the PAT via Managed Identity and calls `POST /api/2.1/jobs/run-now`.
4. **Optional Event-Driven Auto-Trigger:** Add a **Storage events** trigger (`Blob created` on `landing` / `shopify_web/events/` / `.jsonl`) and **Publish All** so every upload automatically fires `pl_metadata_driven_d2c_ingest` (register `Microsoft.EventGrid` on your subscription first if prompted).
5. Click **Validate → Publish All → Debug** (or upload a `.jsonl` to fire via Event Grid).
6. **Screen-record the Monitor tab!** Show:
   - `Lookup_Channel_Metadata` outputting the feed list,
   - `ForEach_D2C_Feed` running parallel Snappy Parquet copies into `offerpulse-lakehouse/bronze/<channel>/ingest_date=2026-12-24/`,
   - `If_Trigger_Databricks_Job` (optional) triggering Delta Bronze → Silver notebooks!

## Step 5 — Clean Up After Recording (Optional)
Once you finish your recording & screenshots, **Delete Resource Group `rg-offerpulse`** if you don't want ongoing storage/ADF/Azure Databricks charges.
