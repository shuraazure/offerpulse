-- Clean SCD Type 2 boundary view: clamps the earliest version per offer_id to 1970-01-01
-- so historical backfills or sessions arriving before the initial snapshot run never orphan!
with ranked as (
    select
        *,
        row_number() over (partition by offer_id order by dbt_valid_from asc) as version_rn
    from {{ ref('dim_offer_scd2') }}
)
select
    offer_id,
    offer_code,
    label,
    badge,
    mechanic,
    discount_pct,
    flat_off_inr,
    min_cart_inr,
    cast(coalesce(max_allowed_discount_pct, 0.30) as double) as max_allowed_discount_pct,
    free_gift_sku,
    free_gift_cogs_inr,
    free_gift_mrp_inr,
    bundle_n_buy,
    bundle_n_free,
    creator_code,
    commission_rate,
    is_active,
    version,
    updated_at,
    updated_by,
    change_reason,
    dbt_scd_id,
    dbt_updated_at,
    case
        when version_rn = 1 then cast('1970-01-01 00:00:00' as timestamp)
        else cast(dbt_valid_from as timestamp)
    end as dbt_valid_from,
    cast(dbt_valid_to as timestamp) as dbt_valid_to
from ranked
