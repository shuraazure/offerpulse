-- Production-deployable Contextual Bandit stats mart (ZERO segment_truth leakage!).
-- Keyed strictly on observable pre-checkout features (`returning`, `new_instant`, `new_comparing`, `new_hesitating`).
select
    context_bucket,
    offer_id,
    max(offer_badge) as offer_badge,
    count(*) as impressions,
    sum(case when converted then 1 else 0 end) as orders,
    {{ safe_divide("sum(case when converted then 1 else 0 end)", "count(*)") }} as cvr,
    sum(session_net_margin_inr) as net_margin_total_inr,
    avg(session_net_margin_inr) as margin_per_imp_inr,
    coalesce(avg(case when converted then session_net_margin_inr end), 350.0) as cond_margin_mean_inr,
    coalesce(stddev_pop(case when converted then session_net_margin_inr end), 320.0) as cond_margin_std_inr
from {{ ref('mart_bandit_training_set') }}
group by context_bucket, offer_id
