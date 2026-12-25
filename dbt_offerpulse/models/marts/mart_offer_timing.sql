-- Gold mart powering the Decision Timing & Hesitation Telemetry view.
-- Uses p50 (median) & p90 tail latency rather than mean alone so idle open tabs do not distort metrics.
-- Grain: (offer_id, converted)
select
    offer_id,
    max(offer_badge) as offer_badge,
    max(offer_label) as offer_label,
    max(mechanic) as mechanic,
    converted,
    count(*) as sessions,
    avg(offer_hover_count) as avg_hovers,
    avg(offer_toggle_count) as avg_toggles,
    coalesce({{ approx_quantile('total_offer_dwell_sec', 0.5) }}, 0.0) as p50_hover_dwell_sec,
    coalesce({{ approx_quantile('total_offer_dwell_sec', 0.9) }}, 0.0) as p90_hover_dwell_sec,
    coalesce({{ approx_quantile('time_to_first_hover_sec', 0.5) }}, 0.0) as p50_to_first_hover_sec,
    coalesce({{ approx_quantile('time_hover_to_atc_sec', 0.5) }}, 0.0) as p50_hover_to_atc_sec,
    coalesce({{ approx_quantile('time_hover_to_atc_sec', 0.9) }}, 0.0) as p90_hover_to_atc_sec,
    coalesce({{ approx_quantile('time_atc_to_checkout_sec', 0.5) }}, 0.0) as p50_atc_to_checkout_sec,
    coalesce({{ approx_quantile('time_atc_to_checkout_sec', 0.9) }}, 0.0) as p90_atc_to_checkout_sec,
    coalesce({{ approx_quantile('time_hover_to_order_sec', 0.5) }}, 0.0) as p50_hover_to_order_sec,
    coalesce({{ approx_quantile('time_hover_to_order_sec', 0.9) }}, 0.0) as p90_hover_to_order_sec
from {{ ref('fct_sessions') }}
where offer_hover_count > 0
group by offer_id, converted
