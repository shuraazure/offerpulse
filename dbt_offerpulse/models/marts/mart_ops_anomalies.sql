-- Finance/Ops anomaly feed capturing real orders that violated business policies
-- (kept IN `fct_orders_net_margin` for accurate P&L reconciliation, excluded from bandit training!).
select
    order_id,
    event_id,
    order_ts,
    offer_id,
    promo_code_entered,
    payment_mode,
    gross_subtotal_inr,
    discount_inr,
    effective_discount_pct,
    gst_liability_inr,
    net_contribution_margin_inr,
    breach_reason,
    is_unknown_sku,
    rto_status
from {{ ref('fct_orders_net_margin') }}
where policy_breach_flag = true
   or is_unknown_sku = true
order by order_ts desc
