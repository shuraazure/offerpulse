# Databricks notebook source
# COMMAND ----------
# MAGIC %md
# MAGIC # OfferPulse — 02 Silver Idempotent Dedup, Orders & Late-Arriving RTO Merge
# MAGIC
# MAGIC Promotes `bronze.events` into `silver.events`, `raw.raw_orders`, and `raw.raw_rto_updates`
# MAGIC using **Delta Lake `MERGE INTO`** so retried webhooks never duplicate revenue and
# MAGIC late-arriving courier COD/RTO statuses reconcile cleanly days after checkout.
# MAGIC Downstream SCD Type 2 offer snapshots, Star Schema, and quality tests run via **dbt-databricks**.

# COMMAND ----------
from delta.tables import DeltaTable
from pyspark.sql import Window
from pyspark.sql import functions as F

try:
    catalog = dbutils.widgets.get("catalog")
except Exception:
    catalog = "offerpulse_dev"

bronze = spark.table(f"{catalog}.bronze.events")

# Deduplicate within micro-batch keeping earliest ingested record per event_id
w_dedup = Window.partitionBy("event_id").orderBy(F.col("ingested_at").asc())
staged_events = (
    bronze.withColumn("rn", F.row_number().over(w_dedup))
    .filter(F.col("rn") == 1)
    .drop("rn")
    .withColumn("event_ts", F.to_timestamp("event_ts"))
)

silver_events_tbl = f"{catalog}.silver.events"
if not spark.catalog.tableExists(silver_events_tbl):
    staged_events.write.format("delta").saveAsTable(silver_events_tbl)
else:
    dt = DeltaTable.forName(spark, silver_events_tbl)
    (
        dt.alias("tgt")
        .merge(staged_events.alias("src"), "tgt.event_id = src.event_id")
        .whenNotMatchedInsertAll()
        .execute()
    )

# Also publish cleaned view/tables into `raw` schema consumed identically by `dbt_offerpulse`
spark.sql(f"CREATE OR REPLACE TABLE {catalog}.raw.raw_events AS SELECT * FROM {silver_events_tbl}")

# COMMAND ----------
# Extract order headers idempotently (keyed on order_id) with true SKU-level COGS lookup
purchase_events = (
    spark.table(silver_events_tbl)
    .filter((F.col("event_type") == "purchase") & F.col("order_id").isNotNull())
    .dropDuplicates(["order_id"])
)

order_cogs_df = (
    purchase_events.select("order_id", F.explode("items").alias("item"))
    .join(
        spark.table(f"{catalog}.raw.raw_products").select("sku", "cogs_inr"),
        on=F.col("item.sku") == F.col("sku"),
        how="left",
    )
    .groupBy("order_id")
    .agg(
        F.sum(F.col("item.qty")).cast("int").alias("items_count"),
        F.sum(F.col("item.qty") * F.col("item.unit_price_inr")).alias("gross_subtotal_inr"),
        F.sum(F.col("item.qty") * F.coalesce(F.col("cogs_inr"), F.lit(0.0))).alias("base_cogs_inr"),
    )
)

orders_df = (
    purchase_events.join(order_cogs_df, on="order_id", how="inner")
    .select(
        "order_id", "event_id", F.col("event_ts").alias("order_ts"),
        "customer_id", "session_hint", "channel", "device", "city_tier",
        "segment_truth", "is_new_customer", "offer_id", "promo_code_entered",
        "payment_mode", "items_count", "gross_subtotal_inr", "base_cogs_inr",
        F.col("discount_inr"), F.col("gift_cogs_inr"),
        F.coalesce("policy_breach_flag", F.lit(False)).alias("policy_breach_flag"),
        F.col("breach_reason"),
        F.coalesce("is_unknown_sku", F.lit(False)).alias("is_unknown_sku"),
        F.coalesce("repeat_30d", F.lit(False)).alias("repeat_30d"),
    )
)

orders_tbl = f"{catalog}.raw.raw_orders"
if not spark.catalog.tableExists(orders_tbl):
    orders_df.write.format("delta").saveAsTable(orders_tbl)
else:
    (
        DeltaTable.forName(spark, orders_tbl).alias("tgt")
        .merge(orders_df.alias("src"), "tgt.order_id = src.order_id")
        .whenNotMatchedInsertAll()
        .execute()
    )

# COMMAND ----------
# Late-arriving COD/RTO status updates (MERGE keeps latest courier status per order_id!)
w_rto = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc(), F.col("event_id").desc())
rto_df = (
    spark.table(silver_events_tbl)
    .filter((F.col("event_type") == "rto_update") & F.col("order_id").isNotNull())
    .withColumn("rn", F.row_number().over(w_rto))
    .filter(F.col("rn") == 1)
    .select(
        "event_id",
        "order_id",
        F.col("event_ts").alias("rto_event_ts"),
        F.col("ingested_at"),
        "rto_status",
        F.coalesce("repeat_30d", F.lit(False)).alias("repeat_30d_final"),
    )
)

rto_tbl = f"{catalog}.raw.raw_rto_updates"
if not spark.catalog.tableExists(rto_tbl):
    rto_df.write.format("delta").saveAsTable(rto_tbl)
else:
    (
        DeltaTable.forName(spark, rto_tbl).alias("tgt")
        .merge(rto_df.alias("src"), "tgt.order_id = src.order_id")
        .whenMatchedUpdate(
            condition="src.rto_event_ts >= tgt.rto_event_ts",
            set={
                "event_id": "src.event_id",
                "rto_event_ts": "src.rto_event_ts",
                "ingested_at": "src.ingested_at",
                "rto_status": "src.rto_status",
                "repeat_30d_final": "src.repeat_30d_final",
            },
        )
        .whenNotMatchedInsertAll()
        .execute()
    )

print("Silver Delta tables updated. Ready for: dbt snapshot && dbt run && dbt test --target databricks")
