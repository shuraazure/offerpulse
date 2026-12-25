-- True Indian D2C contribution margin waterfall:
--   1. Strips 18% GST from GST-inclusive MRP & shipping revenue
--   2. Counts non-refundable 2% PG MDR fee on Prepaid RTO refunds!
--   3. Uses cart-lock PIT anchor (`session_start_ts`) matching `fct_sessions`
--   4. Preserves flagged policy-breach orders (`policy_breach_flag=true`) in Finance P&L
--   5. Marks reward maturity (`is_reward_mature`) for delayed-feedback bandit gating
with session_anchor as (
    select
        order_id,
        session_start_ts as pit_anchor_ts,
        context_bucket,
        hesitation_bucket
    from {{ ref('int_sessions') }}
    where order_id is not null
),
base as (
    select
        o.order_id,
        o.event_id,
        o.order_ts,
        coalesce(sa.pit_anchor_ts, o.order_ts) as pit_anchor_ts,
        coalesce(sa.context_bucket, 'new_instant') as context_bucket,
        coalesce(sa.hesitation_bucket, 'no_hover') as hesitation_bucket,
        o.customer_id,
        o.session_hint,
        o.channel,
        o.device,
        o.city_tier,
        o.segment_truth,
        o.is_new_customer,
        o.offer_id,
        o.promo_code_entered,
        o.payment_mode,
        o.items_count,
        o.gross_subtotal_inr,
        o.base_cogs_inr,
        o.discount_inr,
        o.gift_cogs_inr,
        o.policy_breach_flag,
        o.breach_reason,
        o.is_unknown_sku,
        off.offer_code,
        off.label as offer_label,
        off.badge as offer_badge,
        off.mechanic,
        off.commission_rate,
        off.version as offer_version,
        cast(coalesce(off.max_allowed_discount_pct, {{ var('max_allowed_discount_pct') }}) as double) as max_allowed_discount_pct,
        coalesce(r.rto_status, 'pending') as rto_status,
        r.rto_event_ts,
        r.ingested_at as rto_ingested_at,
        cast(current_timestamp as timestamp) as last_reconciled_at,
        case
            when r.rto_event_ts is not null then {{ diff_hours('o.order_ts', 'r.rto_event_ts') }}
            else 0.0
        end as rto_lag_hours,
        coalesce(r.rto_status = 'rto', false) as is_rto,
        coalesce(r.repeat_30d_final, o.repeat_30d) as repeat_30d_final,
        -- Reward Maturity Gate: terminal courier webhook OR order aged >= 120h
        (
            coalesce(r.rto_status, 'pending') in ('delivered', 'rto')
            or {{ diff_hours('o.order_ts', 'current_timestamp') }} >= {{ var('reward_maturity_hours') }}
        ) as is_reward_mature
    from {{ ref('stg_orders') }} o
    left join session_anchor sa
        on o.order_id = sa.order_id
    left join {{ ref('stg_rto_updates') }} r
        on o.order_id = r.order_id
    left join {{ ref('stg_offer_scd2_clean') }} off
        on o.offer_id = off.offer_id
        and coalesce(sa.pit_anchor_ts, o.order_ts) >= off.dbt_valid_from
        and (off.dbt_valid_to is null or coalesce(sa.pit_anchor_ts, o.order_ts) < off.dbt_valid_to)
),
econ as (
    select
        *,
        greatest(0.0, gross_subtotal_inr - discount_inr) as net_paid_inr,
        case
            when greatest(0.0, gross_subtotal_inr - discount_inr) >= {{ var('free_shipping_threshold_inr') }}
                then 0.0
            else {{ var('customer_shipping_charge_inr') }}
        end as customer_shipping_rev_inr,
        -- Strip 18% GST from GST-inclusive MRP & shipping revenue
        greatest(0.0, gross_subtotal_inr - discount_inr) / {{ var('gst_divisor') }} as net_paid_ex_gst_inr,
        (
            case
                when greatest(0.0, gross_subtotal_inr - discount_inr) >= {{ var('free_shipping_threshold_inr') }}
                    then 0.0
                else {{ var('customer_shipping_charge_inr') }}
            end
        ) / {{ var('gst_divisor') }} as ship_rev_ex_gst_inr,
        (
            greatest(0.0, gross_subtotal_inr - discount_inr)
            + case when greatest(0.0, gross_subtotal_inr - discount_inr) >= {{ var('free_shipping_threshold_inr') }} then 0.0 else {{ var('customer_shipping_charge_inr') }} end
        ) * {{ var('prepaid_pg_fee_rate') }} as prepaid_pg_fee_inr,
        {{ safe_divide('discount_inr', 'gross_subtotal_inr') }} as effective_discount_pct
    from base
),
with_fees as (
    select
        *,
        (net_paid_inr + customer_shipping_rev_inr) - (net_paid_ex_gst_inr + ship_rev_ex_gst_inr) as gst_liability_inr,
        case
            when is_rto then 0.0
            else net_paid_ex_gst_inr * coalesce(commission_rate, 0.0)
        end as creator_commission_inr,
        {{ var('forward_shipping_inr') }}
            + case
                when payment_mode = 'cod' then {{ var('cod_handling_fee_inr') }}
                else prepaid_pg_fee_inr
            end as fulfillment_and_fee_inr
    from econ
)
select
    *,
    -- Margin BEFORE late-arriving RTO courier webhook hits (GST-adjusted Day-0 view)
    (net_paid_ex_gst_inr + ship_rev_ex_gst_inr)
        - base_cogs_inr
        - gift_cogs_inr
        - fulfillment_and_fee_inr
        - (net_paid_ex_gst_inr * coalesce(commission_rate, 0.0)) as pre_rto_margin_inr,
    -- Total cash burn on RTO:
    --   COD RTO:     fwd ₹68 + COD ₹32 + rev ₹78 + dmg ₹28 = ₹206
    --   Prepaid RTO: fwd ₹68 + rev ₹78 + dmg ₹28 + NON-REFUNDABLE 2% PG MDR!
    case
        when is_rto then (
            {{ var('forward_shipping_inr') }}
            + {{ var('rto_reverse_shipping_inr') }}
            + {{ var('rto_damage_writeoff_inr') }}
            + case
                when payment_mode = 'cod' then {{ var('cod_handling_fee_inr') }}
                else prepaid_pg_fee_inr
              end
        )
        else 0.0
    end as rto_loss_inr,
    -- TRUE realized contribution margin (GST stripped + non-refundable PG fee on prepaid RTO!)
    case
        when is_rto then -(
            {{ var('forward_shipping_inr') }}
            + {{ var('rto_reverse_shipping_inr') }}
            + {{ var('rto_damage_writeoff_inr') }}
            + case
                when payment_mode = 'cod' then {{ var('cod_handling_fee_inr') }}
                else prepaid_pg_fee_inr
              end
        )
        else (net_paid_ex_gst_inr + ship_rev_ex_gst_inr)
            - base_cogs_inr
            - gift_cogs_inr
            - fulfillment_and_fee_inr
            - creator_commission_inr
    end as net_contribution_margin_inr,
    -- Explicitly labeled Oracle bleed proxy (uses hidden segment_truth — simulation only!)
    (discount_inr > 0.0 and segment_truth in ('sure_thing', 'routine_loyalist')) as is_oracle_bleed_risk
from with_fees
