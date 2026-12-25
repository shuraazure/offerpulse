"""Synthetic D2C clickstream simulator with hidden ground-truth customer segments.

Generates realistic multi-step journeys (page_view -> pdp_view -> add_to_cart ->
apply_code / apply_code_failed -> checkout_start -> purchase | abandon_cart),
late-arriving COD/RTO status updates, duplicate retries, malformed payloads,
and coupon-stacking exploit attempts.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from offerpulse.catalog import PRODUCT_BY_SKU, PRODUCTS, compute_offer_discount

SEGMENTS = ["persuadable", "sure_thing", "bargain_hunter", "routine_loyalist"]
SEGMENT_WEIGHTS = [0.36, 0.24, 0.22, 0.18]

# Hidden ground-truth CVR matrix: segment -> offer_id -> probability of completing checkout
TRUE_CVR: dict[str, dict[str, float]] = {
    "persuadable": {
        "NO_DISCOUNT": 0.11,
        "PCT_15": 0.25,
        "FLAT_200": 0.28,
        "FREE_MINI": 0.31,   # High perceived value, low COGS -> real winner!
        "B2G1": 0.27,
        "CREATOR_25": 0.32,  # High CVR trap: margin crushed by 25% + 10% commission!
    },
    "sure_thing": {
        "NO_DISCOUNT": 0.45,  # Already buys! Discounts are pure bleed.
        "PCT_15": 0.47,
        "FLAT_200": 0.46,
        "FREE_MINI": 0.49,
        "B2G1": 0.45,
        "CREATOR_25": 0.48,
    },
    "bargain_hunter": {
        "NO_DISCOUNT": 0.04,
        "PCT_15": 0.14,
        "FLAT_200": 0.19,
        "FREE_MINI": 0.11,
        "B2G1": 0.29,
        "CREATOR_25": 0.36,
    },
    "routine_loyalist": {
        "NO_DISCOUNT": 0.39,
        "PCT_15": 0.42,
        "FLAT_200": 0.41,
        "FREE_MINI": 0.48,   # Loves trying a new mini alongside staples!
        "B2G1": 0.43,
        "CREATOR_25": 0.43,
    },
}

# Hidden ground-truth COD share & RTO rates by segment (and extra nudge for steep promos)
TRUE_COD_SHARE: dict[str, float] = {
    "persuadable": 0.38,
    "sure_thing": 0.22,
    "bargain_hunter": 0.68,
    "routine_loyalist": 0.18,
}

TRUE_RTO_RATE_IF_COD: dict[str, float] = {
    "persuadable": 0.13,
    "sure_thing": 0.07,
    "bargain_hunter": 0.34,   # Classic Indian D2C steep-discount COD RTO problem!
    "routine_loyalist": 0.04,
}

# Hidden Day-30 repeat purchase probability by (segment, offer_mechanic)
TRUE_REPEAT_30D: dict[str, dict[str, float]] = {
    "persuadable": {
        "control": 0.24, "percent": 0.20, "flat": 0.22, "free_gift": 0.36, "b2g1": 0.28,
    },
    "sure_thing": {
        "control": 0.42, "percent": 0.36, "flat": 0.38, "free_gift": 0.46, "b2g1": 0.40,
    },
    "bargain_hunter": {
        "control": 0.10, "percent": 0.08, "flat": 0.09, "free_gift": 0.14, "b2g1": 0.11,
    },
    "routine_loyalist": {
        "control": 0.56, "percent": 0.50, "flat": 0.52, "free_gift": 0.63, "b2g1": 0.54,
    },
}


def compute_true_expected_margin_table(offers: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Analytic ground-truth expected contribution margin (INR) per impression by segment & offer.

    Allows the dashboard & tests to measure how accurately Thompson Sampling recovers the
    true optimal offer without needing to pretend synthetic events are real shoppers.
    """
    from offerpulse.config import (
        COD_HANDLING_FEE_INR,
        CUSTOMER_SHIPPING_CHARGE_INR,
        FORWARD_SHIPPING_INR,
        FREE_SHIPPING_THRESHOLD_INR,
        GST_INCLUSIVE_DIVISOR,
        PREPAID_PG_FEE_RATE,
        RTO_DAMAGE_WRITEOFF_INR,
        RTO_REVERSE_SHIPPING_INR,
    )

    typical_baskets = {
        "persuadable": [{"sku": "MX-FLY-STICK", "qty": 1}, {"sku": "MX-SHMP-200", "qty": 1}],
        "sure_thing": [{"sku": "MX-CURL-120", "qty": 1}, {"sku": "MX-LVIN-150", "qty": 1}],
        "bargain_hunter": [{"sku": "MX-FLY-STICK", "qty": 1}, {"sku": "MX-CURL-120", "qty": 1}],
        "routine_loyalist": [{"sku": "MX-KIT-4STP", "qty": 1}],
    }
    out: dict[str, dict[str, float]] = {}
    for seg in SEGMENTS:
        out[seg] = {}
        basket = typical_baskets[seg]
        for off in offers:
            if not off.get("is_active", True):
                continue
            oid = off["offer_id"]
            b = basket + [{"sku": "MX-SGEL-100", "qty": 1}] if oid == "B2G1" else basket
            calc = compute_offer_discount(off, b)
            net_paid = calc["gross_subtotal_inr"] - calc["discount_inr"]
            ship_rev = 0.0 if net_paid >= FREE_SHIPPING_THRESHOLD_INR else CUSTOMER_SHIPPING_CHARGE_INR
            # Strip 18% GST from GST-inclusive MRP & customer shipping charge
            net_paid_ex_gst = net_paid / GST_INCLUSIVE_DIVISOR
            ship_rev_ex_gst = ship_rev / GST_INCLUSIVE_DIVISOR
            cod_p = min(TRUE_COD_SHARE[seg] + (0.08 if oid == "CREATOR_25" else 0.0), 0.85)
            cod_rto_p = min(TRUE_RTO_RATE_IF_COD[seg] + (0.05 if oid == "CREATOR_25" else 0.0), 0.55)
            prepaid_rto_p = 0.018
            pg_fee = (net_paid + ship_rev) * PREPAID_PG_FEE_RATE
            comm = net_paid_ex_gst * float(off.get("commission_rate", 0.0))

            delivered_prepaid = (net_paid_ex_gst + ship_rev_ex_gst) - calc["base_cogs_inr"] - calc["gift_cogs_inr"] - FORWARD_SHIPPING_INR - pg_fee - comm
            delivered_cod = (net_paid_ex_gst + ship_rev_ex_gst) - calc["base_cogs_inr"] - calc["gift_cogs_inr"] - FORWARD_SHIPPING_INR - COD_HANDLING_FEE_INR - comm
            # Indian PGs (Razorpay/Cashfree) generally DO NOT refund MDR on prepaid RTO refunds!
            rto_prepaid = -(FORWARD_SHIPPING_INR + RTO_REVERSE_SHIPPING_INR + RTO_DAMAGE_WRITEOFF_INR + pg_fee)
            rto_cod = -(FORWARD_SHIPPING_INR + COD_HANDLING_FEE_INR + RTO_REVERSE_SHIPPING_INR + RTO_DAMAGE_WRITEOFF_INR)

            exp_prepaid = (1.0 - prepaid_rto_p) * delivered_prepaid + prepaid_rto_p * rto_prepaid
            exp_cod = (1.0 - cod_rto_p) * delivered_cod + cod_rto_p * rto_cod
            exp_order_margin = (1.0 - cod_p) * exp_prepaid + cod_p * exp_cod
            cvr = TRUE_CVR[seg][oid]
            out[seg][oid] = round(cvr * exp_order_margin, 2)
    return out


def _pick_basket(rng: np.random.Generator, segment: str, offer_id: str) -> list[dict[str, Any]]:
    if segment == "routine_loyalist":
        if rng.random() < 0.48:
            return [{"sku": "MX-KIT-4STP", "qty": 1}]
        picks = rng.choice(["MX-SHMP-200", "MX-CURL-120", "MX-LVIN-150", "MX-SGEL-100"], size=2, replace=False)
        items = [{"sku": str(s), "qty": 1} for s in picks]
    elif segment == "bargain_hunter":
        picks = rng.choice(["MX-FLY-STICK", "MX-CURL-120", "MX-TRIO-TRV", "MX-SGEL-100"], size=2, replace=False)
        items = [{"sku": str(s), "qty": 1} for s in picks]
    elif segment == "sure_thing":
        if rng.random() < 0.30:
            items = [{"sku": "MX-KIT-4STP", "qty": 1}]
        else:
            picks = rng.choice(["MX-CURL-120", "MX-LVIN-150", "MX-SHMP-200", "MX-WAX-075"], size=2, replace=False)
            items = [{"sku": str(s), "qty": 1} for s in picks]
    else:  # persuadable
        r = rng.random()
        if r < 0.45:
            items = [{"sku": "MX-FLY-STICK", "qty": 1}, {"sku": str(rng.choice(["MX-SHMP-200", "MX-CURL-120", "MX-LVIN-150"])), "qty": 1}]
        elif r < 0.78:
            items = [{"sku": "MX-TRIO-TRV", "qty": 1}]
        else:
            items = [{"sku": "MX-CURL-120", "qty": 1}, {"sku": "MX-SGEL-100", "qty": 1}]

    if offer_id == "B2G1" and sum(x["qty"] for x in items) < 3:
        extra = str(rng.choice(["MX-FLY-STICK", "MX-SGEL-100", "MX-LVIN-150"]))
        existing = next((x for x in items if x["sku"] == extra), None)
        if existing:
            existing["qty"] += 1
        else:
            items.append({"sku": extra, "qty": 1})

    return [
        {"sku": x["sku"], "qty": x["qty"], "unit_price_inr": PRODUCT_BY_SKU[x["sku"]].mrp_inr}
        for x in items
    ]


def _pick_offer_for_session(
    rng: np.random.Generator,
    active_offers: list[dict[str, Any]],
    segment: str,
    policy_probs: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    if not active_offers:
        raise ValueError("No active offers available")
    if policy_probs and segment in policy_probs:
        ids = [o["offer_id"] for o in active_offers]
        weights = np.array([max(policy_probs[segment].get(oid, 0.02), 0.01) for oid in ids], dtype=float)
        weights /= weights.sum()
        idx = int(rng.choice(len(active_offers), p=weights))
        return active_offers[idx]
    return active_offers[int(rng.integers(0, len(active_offers)))]


def generate_batch_events(
    n_sessions: int,
    offers: list[dict[str, Any]],
    start_ts: datetime | None = None,
    span_hours: float = 240.0,
    seed: int | None = None,
    inject_chaos_rate: float = 0.035,
    policy_probs: dict[str, dict[str, float]] | None = None,
) -> list[dict[str, Any]]:
    """Generate realistic raw events (including optional duplicates, schema drift & late RTOs)."""
    rng = np.random.default_rng(seed)
    active_offers = [o for o in offers if o.get("is_active", True)]
    if not active_offers:
        active_offers = offers

    end_ts = datetime.now(timezone.utc)
    if start_ts is None:
        start_ts = end_ts - timedelta(hours=span_hours)

    raw_events: list[dict[str, Any]] = []
    # Pool of returning customer IDs so D30 repeat & loyalist behavior look authentic
    loyalist_pool = [f"cust_loy_{i:04d}" for i in range(1, max(35, n_sessions // 12))]

    for _i in range(n_sessions):
        seg = str(rng.choice(SEGMENTS, p=SEGMENT_WEIGHTS))
        if seg == "routine_loyalist" and rng.random() < 0.72:
            customer_id = str(rng.choice(loyalist_pool))
            is_new = False
        else:
            customer_id = f"cust_{uuid.uuid4().hex[:10]}"
            is_new = seg != "routine_loyalist" or rng.random() < 0.25

        offset_sec = float(rng.uniform(0.0, span_hours * 3600.0))
        t0 = start_ts + timedelta(seconds=offset_sec)
        session_hint = f"sess_{uuid.uuid4().hex[:10]}"

        offer = _pick_offer_for_session(rng, active_offers, seg, policy_probs=policy_probs)
        oid = offer["offer_id"]
        if oid == "CREATOR_25":
            channel = str(rng.choice(["instagram_inapp", "youtube_bio"], p=[0.78, 0.22]))
        elif oid == "FREE_MINI":
            channel = str(rng.choice(["d2c_web", "instagram_inapp", "youtube_bio"], p=[0.42, 0.34, 0.24]))
        else:
            channel = str(rng.choice(["d2c_web", "instagram_inapp", "whatsapp_retarget"], p=[0.55, 0.30, 0.15]))

        device = str(rng.choice(["mobile_android", "mobile_ios", "desktop"], p=[0.58, 0.28, 0.14]))
        city_tier = str(
            rng.choice(
                ["metro", "tier2", "tier3"],
                p=[0.35, 0.40, 0.25] if seg == "bargain_hunter" else [0.62, 0.28, 0.10],
            )
        )
        basket = _pick_basket(rng, seg, oid)
        calc = compute_offer_discount(offer, basket)
        lead_sku = basket[0]["sku"]

        base_ctx: dict[str, Any] = {
            "customer_id": customer_id,
            "session_hint": session_hint,
            "channel": channel,
            "device": device,
            "city_tier": city_tier,
            "segment_truth": seg,
            "is_new_customer": is_new,
            "sku": lead_sku,
            "offer_id": oid,
            "promo_code_entered": None,
            "cart_value_inr": round(calc["gross_subtotal_inr"], 2),
            "source_system": "web_sdk_v2",
            "schema_version": "1.0",
        }

        def make_ev(
            ev_type: str,
            dt_sec: float,
            _t0: datetime = t0,
            _ctx: dict[str, Any] = base_ctx,
            **extra: Any,
        ) -> dict[str, Any]:
            ts = min(_t0 + timedelta(seconds=dt_sec), end_ts)
            row = {
                "event_id": f"ev_{uuid.uuid4().hex[:14]}",
                "event_ts": ts.isoformat(),
                **_ctx,
                "event_type": ev_type,
            }
            row.update(extra)
            return row

        # Segment-specific behavioral timing fingerprint (seconds & milliseconds)
        timing_profile = {
            "sure_thing":       {"hover_ms": (900, 2200),   "hovers": (1, 1), "toggles": 0, "to_atc": (8, 22),   "to_co": (14, 34),  "to_pay": (14, 30)},
            "routine_loyalist": {"hover_ms": (1800, 4800),  "hovers": (1, 2), "toggles": 1, "to_atc": (6, 18),   "to_co": (12, 28),  "to_pay": (12, 26)},
            "persuadable":      {"hover_ms": (4500, 12500), "hovers": (2, 3), "toggles": 2, "to_atc": (22, 58),  "to_co": (28, 72),  "to_pay": (25, 65)},
            "bargain_hunter":   {"hover_ms": (10000, 24000),"hovers": (2, 4), "toggles": 3, "to_atc": (50, 125), "to_co": (55, 130), "to_pay": (45, 110)},
        }[seg]
        interaction_mode = "desktop_hover" if device == "desktop" else "mobile_viewport"
        other_offer_ids = [o["offer_id"] for o in active_offers if o["offer_id"] != oid]

        # Funnel journey
        raw_events.append(make_ev("page_view", 0.0))
        dt_cursor = float(rng.uniform(8, 28))
        raw_events.append(make_ev("pdp_view", dt_cursor))

        # Emit offer hover / mobile viewport dwell & comparison toggle events
        n_hovers = int(rng.integers(timing_profile["hovers"][0], timing_profile["hovers"][1] + 1))
        prev_oid = oid
        for h_idx in range(n_hovers):
            dwell_ms = int(rng.uniform(*timing_profile["hover_ms"]))
            # Free Mini draws slightly extra curiosity dwell on the badge / min-cart bar
            if oid == "FREE_MINI" and seg in ("persuadable", "routine_loyalist"):
                dwell_ms = int(dwell_ms * 1.15)
            # Abandoners hesitate longer before bouncing
            hover_elem = str(
                rng.choice(
                    ["badge", "coupon_drawer", "min_cart_bar", "pdp_price"],
                    p=[0.35, 0.35, 0.15, 0.15] if seg == "bargain_hunter" else [0.45, 0.20, 0.20, 0.15],
                )
            )
            dt_cursor += max(1.5, dwell_ms / 1000.0)
            hovered_oid = oid
            if h_idx > 0 and other_offer_ids and rng.random() < (0.65 if timing_profile["toggles"] >= 2 else 0.25):
                hovered_oid = str(rng.choice(other_offer_ids))
                raw_events.append(
                    make_ev(
                        "offer_toggle",
                        dt_cursor,
                        offer_id=hovered_oid,
                        from_offer_id=prev_oid,
                        interaction_mode=interaction_mode,
                    )
                )
                prev_oid = hovered_oid
                dt_cursor += float(rng.uniform(1.5, 4.5))
            raw_events.append(
                make_ev(
                    "offer_hover",
                    dt_cursor,
                    offer_id=hovered_oid,
                    dwell_ms=dwell_ms,
                    hover_element=hover_elem,
                    interaction_mode=interaction_mode,
                )
            )

        atc_prob = 0.72 if seg in ("sure_thing", "routine_loyalist") else (0.58 if oid != "NO_DISCOUNT" else 0.38)
        if rng.random() > atc_prob:
            continue

        dt_cursor += float(rng.uniform(*timing_profile["to_atc"]))
        raw_events.append(make_ev("add_to_cart", dt_cursor))

        # Bargain hunters & hesitant persuadables retry invalid/expired codes ("coupon hunting")
        retry_count = 0
        if seg == "bargain_hunter" and rng.random() < 0.52:
            retry_count = int(rng.choice([2, 3]))
        elif seg == "persuadable" and oid == "NO_DISCOUNT" and rng.random() < 0.25:
            retry_count = int(rng.choice([1, 2]))

        dt = dt_cursor + float(rng.uniform(*timing_profile["to_co"]))
        for _ in range(retry_count):
            bad_code = str(rng.choice(["EXPIRED20", "MEGA40", "INSTA30", "SAVE500"]))
            raw_events.append(make_ev("apply_code_failed", dt, promo_code_entered=bad_code))
            dt += float(rng.uniform(8, 25))

        if oid != "NO_DISCOUNT":
            raw_events.append(make_ev("apply_code", dt, promo_code_entered=offer["offer_code"]))
            dt += float(rng.uniform(6, 18))

        raw_events.append(make_ev("checkout_start", dt))
        dt += float(rng.uniform(*timing_profile["to_pay"]))

        # Slight lift/penalty if offer isn't eligible for cart subtotal
        cvr = TRUE_CVR[seg][oid]
        if calc["eligible"] < 0.5 and oid != "NO_DISCOUNT":
            cvr *= 0.68
        # Slight penalty when user hit discount-code failures
        cvr = min(max(cvr - 0.025 * retry_count, 0.02), 0.90)

        if rng.random() <= cvr:
            order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
            cod_prob = TRUE_COD_SHARE[seg] + (0.08 if oid == "CREATOR_25" else 0.0)
            cod_prob = min(cod_prob, 0.85)
            payment_mode = "cod" if rng.random() < cod_prob else "prepaid"
            repeat_prob = TRUE_REPEAT_30D[seg][offer["mechanic"]]
            repeat_30d = bool(rng.random() < repeat_prob)

            purchase_ev = make_ev(
                "purchase",
                dt,
                order_id=order_id,
                payment_mode=payment_mode,
                items=basket,
                discount_inr=calc["discount_inr"],
                gift_cogs_inr=calc["gift_cogs_inr"],
                promo_code_entered=offer["offer_code"] if oid != "NO_DISCOUNT" else None,
                stacked_flag=False,
                repeat_30d=repeat_30d,
            )
            raw_events.append(purchase_ev)

            # Simulate late-arriving courier delivery / COD RTO webhook (2 to 5 days later!)
            if payment_mode == "cod":
                rto_p = min(TRUE_RTO_RATE_IF_COD[seg] + (0.05 if oid == "CREATOR_25" else 0.0), 0.55)
                rto_status = "rto" if rng.random() < rto_p else "delivered"
            else:
                rto_status = "rto" if rng.random() < 0.018 else "delivered"

            lag_hours = float(rng.uniform(36, 120))
            raw_events.append(
                make_ev(
                    "rto_update",
                    dt + lag_hours * 3600.0,
                    order_id=order_id,
                    payment_mode=payment_mode,
                    rto_status=rto_status,
                    repeat_30d=False if rto_status == "rto" else repeat_30d,
                    source_system="courier_webhook_v1",
                )
            )

            # Chaos: occasional duplicate purchase retry (tests idempotent MERGE!)
            if rng.random() < inject_chaos_rate * 0.45:
                dup = dict(purchase_ev)
                raw_events.append(dup)
        else:
            raw_events.append(make_ev("abandon_cart", dt + float(rng.uniform(20, 90))))

    # Chaos: inject small realistic batch of malformed / schema-drift / coupon-stack / bot-speed events
    n_chaos = max(1, int(math.ceil(n_sessions * inject_chaos_rate * 0.25))) if inject_chaos_rate > 0 else 0
    for j in range(n_chaos):
        kind = str(rng.choice(["coupon_stack", "schema_drift", "negative_price", "unknown_sku", "bot_speed"]))
        ts_c = (end_ts - timedelta(minutes=float(rng.uniform(1, 240)))).isoformat()
        if kind == "coupon_stack":
            basket = [{"sku": "MX-CURL-120", "qty": 1, "unit_price_inr": 625.0}, {"sku": "MX-FLY-STICK", "qty": 1, "unit_price_inr": 495.0}]
            gross = 1120.0
            raw_events.append({
                "event_id": f"ev_stack_{uuid.uuid4().hex[:8]}",
                "event_ts": ts_c,
                "customer_id": f"cust_anom_{j}",
                "session_hint": f"sess_anom_{j}",
                "event_type": "purchase",
                "channel": "instagram_inapp",
                "device": "mobile_android",
                "city_tier": "tier2",
                "offer_id": "CREATOR_25",
                "promo_code_entered": "REEL25+SAVE200",
                "cart_value_inr": gross,
                "order_id": f"ORD-STK-{uuid.uuid4().hex[:6].upper()}",
                "payment_mode": "cod",
                "items": basket,
                "discount_inr": 480.0,  # 42.9% effective off -> breaches 30% cap!
                "gift_cogs_inr": 0.0,
                "stacked_flag": True,
                "source_system": "web_sdk_v2",
                "schema_version": "1.0",
            })
        elif kind == "schema_drift":
            raw_events.append({
                "event_id": f"ev_drift_{uuid.uuid4().hex[:8]}",
                "event_ts": ts_c,
                "customer_id": f"cust_bot_{j}",
                "session_hint": f"sess_bot_{j}",
                "event_type": "add_to_cart",
                "sku": "MX-FLY-STICK",
                "offer_id": "PCT_15",
                "unexpected_v3_field": "scraper_injected",
                "source_system": "web_sdk_v3_rogue",
            })
        elif kind == "negative_price":
            raw_events.append({
                "event_id": f"ev_neg_{uuid.uuid4().hex[:8]}",
                "event_ts": ts_c,
                "customer_id": f"cust_bad_{j}",
                "session_hint": f"sess_bad_{j}",
                "event_type": "add_to_cart",
                "sku": "MX-CURL-120",
                "cart_value_inr": -499.0,
                "offer_id": "FLAT_200",
                "source_system": "web_sdk_v2",
            })
        elif kind == "bot_speed":
            raw_events.append({
                "event_id": f"ev_bot_{uuid.uuid4().hex[:8]}",
                "event_ts": ts_c,
                "customer_id": f"cust_scraper_{j}",
                "session_hint": f"sess_scraper_{j}",
                "event_type": "offer_hover",
                "offer_id": "CREATOR_25",
                "dwell_ms": 9,
                "hover_element": "coupon_drawer",
                "interaction_mode": "desktop_hover",
                "source_system": "headless_bot_v1",
            })
        else:
            raw_events.append({
                "event_id": f"ev_sku_{uuid.uuid4().hex[:8]}",
                "event_ts": ts_c,
                "customer_id": f"cust_sku_{j}",
                "session_hint": f"sess_sku_{j}",
                "event_type": "pdp_view",
                "sku": "MX-GHOST-999",
                "offer_id": "NO_DISCOUNT",
                "source_system": "web_sdk_v2",
            })

    return raw_events


def sample_offer_preview_skus() -> list[dict[str, Any]]:
    return [
        {
            "sku": p.sku,
            "name": p.name,
            "subtitle": p.subtitle,
            "category": p.category,
            "role": p.role,
            "mrp_inr": p.mrp_inr,
            "cogs_inr": p.cogs_inr,
            "volume_label": p.volume_label,
            "accent_hex": p.accent_hex,
            "hair_types": p.hair_types,
            "rating": p.rating,
            "art_kind": p.art_kind,
        }
        for p in PRODUCTS
    ]
