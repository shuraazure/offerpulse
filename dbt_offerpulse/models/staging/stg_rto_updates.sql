-- Keep the latest courier status per order_id (idempotent late-arriving reconciliation).
-- Preserves `ingested_at` (processing time) so incremental watermarks never drop delayed backfills!
with ranked as (
    select
        order_id,
        event_id,
        cast(rto_event_ts as timestamp) as rto_event_ts,
        cast(ingested_at as timestamp) as ingested_at,
        rto_status,
        coalesce(repeat_30d_final, false) as repeat_30d_final,
        row_number() over (
            partition by order_id
            order by cast(rto_event_ts as timestamp) desc, event_id desc
        ) as rn
    from {{ source('offerpulse_raw', 'raw_rto_updates') }}
)
select
    order_id,
    event_id,
    rto_event_ts,
    ingested_at,
    rto_status,
    repeat_30d_final
from ranked
where rn = 1
