{% snapshot dim_offer_scd2 %}

{{
    config(
      target_schema='snapshots',
      unique_key='offer_id',
      strategy='check',
      check_cols=[
        'discount_pct',
        'flat_off_inr',
        'min_cart_inr',
        'max_allowed_discount_pct',
        'free_gift_cogs_inr',
        'commission_rate',
        'is_active'
      ],
      invalidate_hard_deletes=True
    )
}}

select
    offer_id,
    offer_code,
    label,
    badge,
    mechanic,
    cast(discount_pct as double) as discount_pct,
    cast(flat_off_inr as double) as flat_off_inr,
    cast(min_cart_inr as double) as min_cart_inr,
    cast(coalesce(max_allowed_discount_pct, 0.30) as double) as max_allowed_discount_pct,
    free_gift_sku,
    cast(free_gift_cogs_inr as double) as free_gift_cogs_inr,
    cast(free_gift_mrp_inr as double) as free_gift_mrp_inr,
    cast(bundle_n_buy as integer) as bundle_n_buy,
    cast(bundle_n_free as integer) as bundle_n_free,
    creator_code,
    cast(commission_rate as double) as commission_rate,
    coalesce(is_active, true) as is_active,
    cast(version as integer) as version,
    cast(updated_at as timestamp) as updated_at,
    updated_by,
    change_reason
from {{ source('offerpulse_raw', 'raw_offers') }}

{% endsnapshot %}
