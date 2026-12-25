-- Gold mart powering Elasticity Analytics & Oracle Benchmark (`segment_truth` grain).
-- Reads strictly from `mart_bandit_training_set` so immature pending COD orders & policy
-- breach orders never bias CVR, margin/impression, or conditional margin posteriors!
with agg as (
    select
        segment_truth,
        offer_id,
        max(offer_label) as offer_label,
        max(offer_badge) as offer_badge,
        max(mechanic) as mechanic,
        count(*) as impressions,
        sum(case when converted then 1 else 0 end) as orders,
        sum(session_net_margin_inr) as net_margin_total_inr,
        sum(discount_inr) as discount_total_inr,
        avg(session_net_margin_inr) as margin_per_imp_inr,
        coalesce(stddev_pop(session_net_margin_inr), 110.0) as margin_per_imp_std,
        -- Stage-2 conditional net margin stats (ONLY over converted orders!)
        coalesce(avg(case when converted then session_net_margin_inr end), 350.0) as cond_margin_mean_inr,
        coalesce(stddev_pop(case when converted then session_net_margin_inr end), 320.0) as cond_margin_std_inr,
        sum(is_rto_int) as rto_orders,
        sum(is_repeat_int) as repeat_30d_orders
    from {{ ref('mart_bandit_training_set') }}
    group by segment_truth, offer_id
),
ctrl as (
    select
        segment_truth,
        margin_per_imp_inr as ctrl_margin_per_imp_inr,
        {{ safe_divide('orders', 'impressions') }} as ctrl_cvr
    from agg
    where offer_id = 'NO_DISCOUNT'
),
fin_totals as (
    select
        s.segment_truth,
        s.offer_id,
        sum(coalesce(o.gross_subtotal_inr, 0.0)) as gross_rev_total_inr,
        sum(coalesce(o.gift_cogs_inr, 0.0)) as gift_cogs_total_inr,
        sum(coalesce(o.creator_commission_inr, 0.0)) as commission_total_inr,
        sum(coalesce(o.rto_loss_inr, 0.0)) as rto_loss_total_inr,
        sum(case when o.payment_mode = 'cod' then 1 else 0 end) as cod_orders,
        sum(case when coalesce(o.is_oracle_bleed_risk, false) then 1 else 0 end) as bleed_risk_orders
    from {{ ref('fct_sessions') }} s
    left join {{ ref('fct_orders_net_margin') }} o
        on s.order_id = o.order_id
    group by s.segment_truth, s.offer_id
)
select
    a.segment_truth,
    a.offer_id,
    a.offer_label,
    a.offer_badge,
    a.mechanic,
    a.impressions,
    a.orders,
    {{ safe_divide('a.orders', 'a.impressions') }} as cvr,
    coalesce(f.gross_rev_total_inr, 0.0) as gross_rev_total_inr,
    a.discount_total_inr,
    coalesce(f.gift_cogs_total_inr, 0.0) as gift_cogs_total_inr,
    coalesce(f.commission_total_inr, 0.0) as commission_total_inr,
    coalesce(f.rto_loss_total_inr, 0.0) as rto_loss_total_inr,
    a.net_margin_total_inr,
    a.margin_per_imp_inr,
    a.margin_per_imp_std,
    a.cond_margin_mean_inr,
    a.cond_margin_std_inr,
    a.rto_orders,
    coalesce(f.cod_orders, 0) as cod_orders,
    a.repeat_30d_orders,
    coalesce(f.bleed_risk_orders, 0) as bleed_risk_orders,
    {{ safe_divide('a.rto_orders', 'a.orders') }} as rto_rate,
    {{ safe_divide('coalesce(f.cod_orders, 0)', 'a.orders') }} as cod_share,
    {{ safe_divide('a.repeat_30d_orders', 'a.orders') }} as repeat_30d_rate,
    {{ safe_divide('coalesce(f.bleed_risk_orders, 0)', 'a.orders') }} as bleed_risk_share,
    a.margin_per_imp_inr - coalesce(c.ctrl_margin_per_imp_inr, 0.0) as uplift_margin_vs_ctrl_inr,
    {{ safe_divide('a.orders', 'a.impressions') }} - coalesce(c.ctrl_cvr, 0.0) as uplift_cvr_vs_ctrl
from agg a
left join ctrl c
    on a.segment_truth = c.segment_truth
left join fin_totals f
    on a.segment_truth = f.segment_truth
    and a.offer_id = f.offer_id
