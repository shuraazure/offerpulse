# Databricks notebook source
# COMMAND ----------
# MAGIC %md
# MAGIC # OfferPulse — 01 Bronze Ingestion & Quarantine DLQ (Databricks Free Edition)
# MAGIC
# MAGIC Ingests raw D2C storefront clickstream JSON files from a **Unity Catalog Volume** into
# MAGIC **Bronze Delta tables** using explicit schema enforcement, **technical DLQ** routing for
# MAGIC malformed / schema-drift / bot-speed (`<50ms`) rows (while keeping schema-valid coupon-stack
# MAGIC breach orders **in** Finance P&L tagged `policy_breach_flag = true`),
# MAGIC and ingestion audit metadata (`ingested_at`, `batch_id`, `source_file`).

# COMMAND ----------
from pyspark.sql import functions as F
from pyspark.sql.types import (
    ArrayType,
    BooleanType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

# Parameters (compatible with Databricks Asset Bundles & Jobs UI)
try:
    catalog = dbutils.widgets.get("catalog")
except Exception:
    catalog = "offerpulse_dev"
try:
    raw_volume = dbutils.widgets.get("raw_volume")
except Exception:
    raw_volume = f"/Volumes/{catalog}/landing/events"

spark.sql(f"CREATE CATALOG IF NOT EXISTS {catalog}")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.bronze")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.silver")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.raw")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.snapshots")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.gold")

# COMMAND ----------
item_schema = StructType(
    [
        StructField("sku", StringType(), False),
        StructField("qty", IntegerType(), False),
        StructField("unit_price_inr", DoubleType(), False),
    ]
)

event_schema = StructType(
    [
        StructField("event_id", StringType(), False),
        StructField("event_ts", StringType(), False),
        StructField("customer_id", StringType(), False),
        StructField("session_hint", StringType(), False),
        StructField("event_type", StringType(), False),
        StructField("channel", StringType(), True),
        StructField("device", StringType(), True),
        StructField("city_tier", StringType(), True),
        StructField("segment_truth", StringType(), True),
        StructField("is_new_customer", BooleanType(), True),
        StructField("sku", StringType(), True),
        StructField("offer_id", StringType(), True),
        StructField("promo_code_entered", StringType(), True),
        StructField("cart_value_inr", DoubleType(), True),
        StructField("order_id", StringType(), True),
        StructField("payment_mode", StringType(), True),
        StructField("items", ArrayType(item_schema), True),
        StructField("discount_inr", DoubleType(), True),
        StructField("gift_cogs_inr", DoubleType(), True),
        StructField("stacked_flag", BooleanType(), True),
        StructField("rto_status", StringType(), True),
        StructField("repeat_30d", BooleanType(), True),
        StructField("dwell_ms", IntegerType(), True),
        StructField("hover_element", StringType(), True),
        StructField("from_offer_id", StringType(), True),
        StructField("interaction_mode", StringType(), True),
        StructField("policy_breach_flag", BooleanType(), True),
        StructField("breach_reason", StringType(), True),
        StructField("is_unknown_sku", BooleanType(), True),
        StructField("source_system", StringType(), True),
        StructField("schema_version", StringType(), True),
        StructField("_corrupt_record", StringType(), True),
    ]
)

ALLOWED_EVENT_TYPES = [
    "page_view", "pdp_view", "offer_hover", "offer_toggle", "add_to_cart",
    "apply_code", "apply_code_failed", "checkout_start", "abandon_cart",
    "purchase", "rto_update",
]
MAX_DISCOUNT_PCT = 0.30

# COMMAND ----------
# Batch/Autoloader-compatible JSON read with PERMISSIVE mode + _corrupt_record capture
raw_df = (
    spark.read.format("json")
    .schema(event_schema)
    .option("mode", "PERMISSIVE")
    .option("columnNameOfCorruptRecord", "_corrupt_record")
    .load(raw_volume)
    .withColumn("ingested_at", F.current_timestamp())
    .withColumn("batch_id", F.concat(F.lit("dbx_"), F.date_format(F.current_timestamp(), "yyyyMMdd_HHmmss")))
    .withColumn("source_file", F.col("_metadata.file_path"))
    .withColumn("gross_calc", F.expr("aggregate(items, 0D, (acc, x) -> acc + x.qty * x.unit_price_inr)"))
    .withColumn(
        "effective_discount_pct",
        F.when(F.col("gross_calc") > 0, F.coalesce(F.col("discount_inr"), F.lit(0.0)) / F.col("gross_calc")).otherwise(F.lit(0.0)),
    )
)

# Technical DLQ ONLY (structurally unprocessable or non-human speed <50ms).
# Real purchase orders breaching the >30% coupon cap stay IN Silver/Gold Finance P&L
# stamped with `policy_breach_flag = true` and excluded from bandit training!
classified = (
    raw_df.withColumn(
        "dlq_reason",
        F.when(F.col("_corrupt_record").isNotNull(), F.lit("SCHEMA_DRIFT"))
        .when(F.col("event_id").isNull() | F.col("event_ts").isNull(), F.lit("SCHEMA_VIOLATION"))
        .when(~F.col("event_type").isin(ALLOWED_EVENT_TYPES), F.lit("INVALID_EVENT_TYPE"))
        .when(F.coalesce(F.col("cart_value_inr"), F.lit(0.0)) < 0, F.lit("INVALID_AMOUNT"))
        .when(
            (F.col("event_type") == "offer_hover") & (F.col("dwell_ms").isNotNull()) & (F.col("dwell_ms") < 50),
            F.lit("BOT_SPEED_ANOMALY"),
        )
        .otherwise(F.lit(None).cast(StringType())),
    )
    .withColumn(
        "allowed_discount_cap",
        F.when(F.col("offer_id") == "B2G1", F.lit(0.334)).otherwise(F.lit(MAX_DISCOUNT_PCT)),
    )
    .withColumn(
        "policy_breach_flag",
        (F.col("event_type") == "purchase")
        & (F.coalesce(F.col("stacked_flag"), F.lit(False)) | (F.col("effective_discount_pct") > F.col("allowed_discount_cap"))),
    )
    .withColumn(
        "breach_reason",
        F.when(F.col("policy_breach_flag"), F.lit("COUPON_STACK_BREACH")).otherwise(F.lit(None).cast(StringType())),
    )
    .withColumn(
        "is_unknown_sku",
        F.coalesce(F.col("is_unknown_sku"), F.lit(False)),
    )
)

dlq_df = classified.filter(F.col("dlq_reason").isNotNull()).select(
    F.concat(F.lit("dlq_"), F.coalesce(F.col("event_id"), F.lit("UNKNOWN")), F.lit("_"), F.col("dlq_reason")).alias("dlq_id"),
    F.col("event_id"),
    F.col("dlq_reason").alias("reason_code"),
    F.col("effective_discount_pct"),
    F.col("source_file"),
    F.col("_corrupt_record"),
    F.col("ingested_at").alias("quarantined_at"),
)

valid_df = classified.filter(F.col("dlq_reason").isNull()).drop("_corrupt_record", "dlq_reason")

# COMMAND ----------
(
    valid_df.write.format("delta")
    .mode("append")
    .option("mergeSchema", "true")
    .saveAsTable(f"{catalog}.bronze.events")
)

(
    dlq_df.write.format("delta")
    .mode("append")
    .saveAsTable(f"{catalog}.bronze.dlq")
)

print(f"Bronze valid rows: {valid_df.count()} | Quarantined to DLQ: {dlq_df.count()}")
