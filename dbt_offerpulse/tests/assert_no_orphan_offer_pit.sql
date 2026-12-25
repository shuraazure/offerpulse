-- Hard quality gate: every session exposure must resolve cleanly to a valid SCD Type 2 offer window.
select
    session_id,
    offer_id,
    session_start_ts
from {{ ref('int_offer_exposures_pit') }}
where offer_label is null
