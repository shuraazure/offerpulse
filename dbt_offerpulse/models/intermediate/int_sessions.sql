-- 30-min inactivity sessionization + deterministic last-touch tie-breaking + observable context bucket
with click_events as (
    select *
    from {{ ref('stg_events') }}
    where event_type != 'rto_update'
),
with_lag as (
    select
        *,
        lag(event_ts) over (
            partition by customer_id, session_hint
            order by event_ts, event_id
        ) as prev_event_ts
    from click_events
),
flagged as (
    select
        *,
        case
            when prev_event_ts is null then 1
            when {{ diff_minutes('prev_event_ts', 'event_ts') }} > {{ var('session_timeout_minutes') }} then 1
            else 0
        end as is_new_session
    from with_lag
),
numbered as (
    select
        *,
        sum(is_new_session) over (
            partition by customer_id, session_hint
            order by event_ts, event_id
            rows between unbounded preceding and current row
        ) as session_seq
    from flagged
),
rolled as (
    select
        customer_id || '__' || session_hint || '__' || {{ as_string('session_seq') }} as session_id,
        customer_id,
        session_hint,
        min(event_ts) as session_start_ts,
        max(event_ts) as session_end_ts,
        max(channel) as channel,
        max(device) as device,
        max(city_tier) as city_tier,
        max(segment_truth) as segment_truth,
        max(source_system) as source_system,
        max(case when is_new_customer then 1 else 0 end) = 1 as is_new_customer,
        -- Deterministic cross-stage priority WITH last-touch (max_by / arg_max) tie-breaking within stage!
        coalesce(
            {{ last_by_ts("case when event_type = 'purchase' then offer_id end", "case when event_type = 'purchase' then event_ts end") }},
            {{ last_by_ts("case when event_type = 'checkout_start' then offer_id end", "case when event_type = 'checkout_start' then event_ts end") }},
            {{ last_by_ts("case when event_type = 'add_to_cart' then offer_id end", "case when event_type = 'add_to_cart' then event_ts end") }},
            {{ last_by_ts("case when event_type = 'page_view' then offer_id end", "case when event_type = 'page_view' then event_ts end") }},
            {{ last_by_ts('offer_id', 'event_ts') }}
        ) as offer_id,
        max(cart_value_inr) as max_cart_value_inr,
        count(*) as event_count,
        sum(case when event_type = 'add_to_cart' then 1 else 0 end) as atc_events,
        sum(case when event_type = 'apply_code_failed' then 1 else 0 end) as failed_coupon_attempts,
        sum(case when event_type = 'apply_code' then 1 else 0 end) as applied_coupon_events,
        sum(case when event_type = 'checkout_start' then 1 else 0 end) as checkout_events,
        sum(case when event_type = 'abandon_cart' then 1 else 0 end) as abandon_events,
        sum(case when event_type = 'purchase' then 1 else 0 end) > 0 as converted,
        max(case when event_type = 'purchase' then order_id else null end) as order_id,
        sum(case when event_type = 'apply_code_failed' then 1 else 0 end) >= 2 as is_coupon_hunter,

        -- Behavioral timing & micro-interaction telemetry
        sum(case when event_type = 'offer_hover' then 1 else 0 end) as offer_hover_count,
        sum(case when event_type = 'offer_toggle' then 1 else 0 end) as offer_toggle_count,
        sum(case when event_type = 'offer_hover' then coalesce(dwell_ms, 0) else 0 end) / 1000.0 as total_offer_dwell_sec,
        avg(case when event_type = 'offer_hover' then cast(dwell_ms as double) else null end) as avg_offer_dwell_ms,
        sum(case when event_type = 'offer_hover' and interaction_mode = 'desktop_hover' then 1 else 0 end) as desktop_hover_events,
        sum(case when event_type = 'offer_hover' and interaction_mode = 'mobile_viewport' then 1 else 0 end) as mobile_dwell_events,
        min(case when event_type = 'offer_hover' then event_ts else null end) as first_offer_hover_ts,
        min(case when event_type = 'add_to_cart' then event_ts else null end) as first_atc_ts,
        min(case when event_type = 'checkout_start' then event_ts else null end) as first_checkout_ts,
        min(case when event_type = 'purchase' then event_ts else null end) as purchase_ts
    from numbered
    group by customer_id, session_hint, session_seq
)
select
    *,
    case
        when first_offer_hover_ts is not null
            then greatest(0.0, {{ diff_seconds('session_start_ts', 'first_offer_hover_ts') }})
        else null
    end as time_to_first_hover_sec,
    case
        when first_offer_hover_ts is not null and first_atc_ts is not null
            then greatest(0.0, {{ diff_seconds('first_offer_hover_ts', 'first_atc_ts') }})
        else null
    end as time_hover_to_atc_sec,
    case
        when first_atc_ts is not null and first_checkout_ts is not null
            then greatest(0.0, {{ diff_seconds('first_atc_ts', 'first_checkout_ts') }})
        else null
    end as time_atc_to_checkout_sec,
    case
        when first_offer_hover_ts is not null and purchase_ts is not null
            then greatest(0.0, {{ diff_seconds('first_offer_hover_ts', 'purchase_ts') }})
        else null
    end as time_hover_to_order_sec,
    case
        when offer_hover_count = 0 then 'no_hover'
        when total_offer_dwell_sec < 3.0 then 'instant_lt3s'
        when total_offer_dwell_sec <= 10.0 then 'comparing_3_10s'
        else 'hesitating_gt10s'
    end as hesitation_bucket,
    -- Strictly observable pre-checkout routing context (ZERO segment_truth leakage!)
    case
        when not is_new_customer then 'returning'
        when offer_hover_count = 0 or total_offer_dwell_sec < 3.0 then 'new_instant'
        when total_offer_dwell_sec <= 10.0 then 'new_comparing'
        else 'new_hesitating'
    end as context_bucket
from rolled
