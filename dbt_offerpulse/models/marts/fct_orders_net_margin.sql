-- depends_on: {{ ref('stg_rto_updates') }}
-- Incremental MERGE fact table handling late-arriving courier RTO updates (36-120h lag).
-- Watermarks late courier webhooks on PROCESSING TIME (`ingested_at` vs `last_reconciled_at`),
-- NOT event time (`rto_event_ts`), so multi-day courier outage backfills are never silently missed!
{{
    config(
        materialized='incremental',
        unique_key='order_id',
        incremental_strategy='merge',
        on_schema_change='sync_all_columns'
    )
}}

select *
from {{ ref('int_orders_reconciled') }}

{% if is_incremental() %}
where order_ts >= (
    select coalesce({{ days_ago_expr('max(order_ts)', 7) }}, cast('1970-01-01 00:00:00' as timestamp))
    from {{ this }}
)
or order_id in (
    select order_id
    from {{ ref('stg_rto_updates') }}
    where ingested_at >= (
        select coalesce({{ hours_ago_expr('max(last_reconciled_at)', 1) }}, cast('1970-01-01 00:00:00' as timestamp))
        from {{ this }}
    )
)
{% endif %}
