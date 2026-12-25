select
    customer_id,
    min(session_start_ts) as first_seen_ts,
    max(session_end_ts) as last_seen_ts,
    count(*) as total_sessions,
    sum(case when converted then 1 else 0 end) as total_orders,
    max(segment_truth) as segment_truth,
    max(city_tier) as city_tier,
    max(case when is_coupon_hunter then 1 else 0 end) = 1 as ever_coupon_hunted
from {{ ref('int_offer_exposures_pit') }}
group by customer_id
