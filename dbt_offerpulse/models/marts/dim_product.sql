select
    sku,
    name,
    category,
    role,
    cast(mrp_inr as double) as mrp_inr,
    cast(cogs_inr as double) as cogs_inr,
    cast(mrp_inr as double) - cast(cogs_inr as double) as gross_profit_inr,
    volume_label,
    hair_types,
    cast(coalesce(gst_rate, 0.18) as double) as gst_rate,
    coalesce(is_unknown_sku, false) as is_unknown_sku
from {{ source('offerpulse_raw', 'raw_products') }}
