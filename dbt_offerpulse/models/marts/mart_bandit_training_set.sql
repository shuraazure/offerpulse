-- Cohort-level Reward-Maturity-Gated training mart for the Two-Stage Thompson Sampling Bandit.
-- CRITICAL FIX (eliminates selection bias):
--   Applies the 120h maturity gate at the **SESSION COHORT** level so BOTH converted and
--   non-converted sessions from the exact same time window enter together!
--   (Never mixes 0-hour non-converters with 120-hour-only converters.)
-- Also excludes `policy_breach_flag = true` & `is_unknown_sku = true`, while keeping ALL
-- rows inside `fct_orders_net_margin` so Finance P&L reconciles 100%!
with cutoff as (
    select {{ hours_ago_expr('max(session_start_ts)', var('reward_maturity_hours')) }} as mature_cutoff_ts
    from {{ ref('fct_sessions') }}
),
session_joined as (
    select
        s.session_id,
        s.session_start_ts,
        s.segment_truth,
        s.context_bucket,
        s.offer_id,
        s.offer_label,
        s.offer_badge,
        s.mechanic,
        s.converted,
        o.order_id,
        o.is_reward_mature,
        o.policy_breach_flag,
        o.is_unknown_sku,
        coalesce(o.net_contribution_margin_inr, 0.0) as session_net_margin_inr,
        coalesce(o.discount_inr, 0.0) as discount_inr,
        case when coalesce(o.is_rto, false) then 1 else 0 end as is_rto_int,
        case when coalesce(o.repeat_30d_final, false) then 1 else 0 end as is_repeat_int
    from {{ ref('fct_sessions') }} s
    left join {{ ref('fct_orders_net_margin') }} o
        on s.order_id = o.order_id
    cross join cutoff c
    where s.session_start_ts <= c.mature_cutoff_ts
)
select *
from session_joined
where
    (not converted)
    or (
        coalesce(policy_breach_flag, false) = false
        and coalesce(is_unknown_sku, false) = false
    )
