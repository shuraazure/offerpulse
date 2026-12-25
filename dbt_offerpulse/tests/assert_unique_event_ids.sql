-- Hard quality gate: Bronze -> Silver dedup must guarantee unique event_id values.
select
    event_id,
    count(*) as dup_count
from {{ ref('stg_events') }}
group by event_id
having count(*) > 1
