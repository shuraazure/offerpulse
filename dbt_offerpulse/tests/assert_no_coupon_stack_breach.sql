-- Hard quality gate: zero UNFLAGGED orders in Gold may exceed their OFFER'S discount ceiling
-- (e.g. B2G1 = 33.4% for 3 identical items, all other offers = 30.0%).
-- Real policy-breach purchases are preserved in Finance P&L with `policy_breach_flag = true`.
select
    order_id,
    offer_id,
    gross_subtotal_inr,
    discount_inr,
    effective_discount_pct,
    max_allowed_discount_pct
from {{ ref('fct_orders_net_margin') }}
where effective_discount_pct > coalesce(max_allowed_discount_pct, {{ var('max_allowed_discount_pct') }}) + 0.0001
  and coalesce(policy_breach_flag, false) = false
