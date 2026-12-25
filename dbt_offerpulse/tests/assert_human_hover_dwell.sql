-- Hard quality gate: all promoted hover/viewport dwell events must pass the 50ms human speed floor.
select
    event_id,
    offer_id,
    dwell_ms,
    source_system
from {{ ref('stg_events') }}
where event_type = 'offer_hover'
  and dwell_ms is not null
  and dwell_ms < 50
