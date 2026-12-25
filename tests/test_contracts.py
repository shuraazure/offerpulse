"""Contract validation tests: Technical DLQ vs Business Policy Anomaly boundary."""

from offerpulse.contracts import validate_event_payload


def _base_purchase(**overrides):
    ev = {
        "event_id": "ev_test_0001",
        "event_ts": "2026-12-20T12:00:00+00:00",
        "customer_id": "cust_001",
        "session_hint": "sess_001",
        "event_type": "purchase",
        "channel": "d2c_web",
        "device": "mobile_ios",
        "city_tier": "metro",
        "sku": "MX-CURL-120",
        "offer_id": "PCT_15",
        "cart_value_inr": 625.0,
        "order_id": "ORD-TEST-1",
        "payment_mode": "prepaid",
        "items": [{"sku": "MX-CURL-120", "qty": 1, "unit_price_inr": 625.0}],
        "discount_inr": 93.75,
        "gift_cogs_inr": 0.0,
        "stacked_flag": False,
    }
    ev.update(overrides)
    return ev


def test_valid_purchase_passes_unflagged():
    clean, dlq = validate_event_payload(_base_purchase())
    assert clean is not None
    assert dlq is None
    assert clean["policy_breach_flag"] is False
    assert clean["order_id"] == "ORD-TEST-1"


def test_coupon_stack_purchase_stays_in_pnl_flagged():
    """Real stacked-coupon purchases must NOT drop into DLQ (preserves Finance P&L!)."""
    clean, dlq = validate_event_payload(_base_purchase(discount_inr=280.0, stacked_flag=True))
    assert dlq is None
    assert clean is not None
    assert clean["policy_breach_flag"] is True
    assert clean["breach_reason"] == "COUPON_STACK_BREACH"


def test_effective_discount_over_30_pct_without_flag_still_flagged():
    clean, dlq = validate_event_payload(_base_purchase(discount_inr=250.0, stacked_flag=False))
    assert dlq is None
    assert clean is not None
    assert clean["policy_breach_flag"] is True
    assert "COUPON_STACK_BREACH" in (clean["breach_reason"] or "")


def test_unknown_sku_purchase_kept_via_late_dim_flag():
    clean, dlq = validate_event_payload(
        _base_purchase(
            sku="MX-NEW-999",
            items=[{"sku": "MX-NEW-999", "qty": 1, "unit_price_inr": 499.0}],
            discount_inr=0.0,
        )
    )
    assert dlq is None
    assert clean is not None
    assert clean["is_unknown_sku"] is True
    assert clean["policy_breach_flag"] is True


def test_unknown_sku_click_noise_goes_to_dlq():
    clean, dlq = validate_event_payload(
        {
            "event_id": "ev_click_sku_1",
            "event_ts": "2026-12-20T12:00:00+00:00",
            "customer_id": "cust_001",
            "session_hint": "sess_001",
            "event_type": "pdp_view",
            "sku": "MX-FAKE-999",
        }
    )
    assert clean is None
    assert dlq is not None
    assert dlq["reason_code"] == "UNKNOWN_SKU"


def test_schema_drift_extra_field_quarantined():
    clean, dlq = validate_event_payload(_base_purchase(rogue_field="scraper"))
    assert clean is None
    assert dlq is not None
    assert dlq["reason_code"] == "SCHEMA_DRIFT"


def test_negative_amount_quarantined():
    clean, dlq = validate_event_payload(_base_purchase(cart_value_inr=-100.0))
    assert clean is None
    assert dlq is not None
    assert dlq["reason_code"] == "INVALID_AMOUNT"


def test_bot_speed_hover_quarantined():
    clean, dlq = validate_event_payload(
        {
            "event_id": "ev_hover_bot_1",
            "event_ts": "2026-12-20T12:00:00+00:00",
            "customer_id": "cust_bot",
            "session_hint": "sess_bot",
            "event_type": "offer_hover",
            "offer_id": "CREATOR_25",
            "dwell_ms": 12,
            "hover_element": "coupon_drawer",
            "interaction_mode": "desktop_hover",
        }
    )
    assert clean is None
    assert dlq is not None
    assert dlq["reason_code"] == "BOT_SPEED_ANOMALY"


def test_human_hover_passes():
    clean, dlq = validate_event_payload(
        {
            "event_id": "ev_hover_hum_1",
            "event_ts": "2026-12-20T12:00:00+00:00",
            "customer_id": "cust_real",
            "session_hint": "sess_real",
            "event_type": "offer_hover",
            "offer_id": "FREE_MINI",
            "dwell_ms": 3400,
            "hover_element": "badge",
            "interaction_mode": "desktop_hover",
        }
    )
    assert clean is not None
    assert dlq is None
    assert clean["dwell_ms"] == 3400


def test_b2g1_identical_skus_33_pct_is_legitimate():
    """Buy 2 Get 1 Free on 3 identical SKUs equals 33.33% off — must NOT flag breach."""
    clean, dlq = validate_event_payload(
        _base_purchase(
            offer_id="B2G1",
            items=[{"sku": "MX-SHMP-200", "qty": 3, "unit_price_inr": 555.0}],
            cart_value_inr=1665.0,
            discount_inr=555.0,  # exactly 33.33%
            stacked_flag=False,
        )
    )
    assert dlq is None
    assert clean is not None
    assert clean["policy_breach_flag"] is False


def test_b2g1_stacked_over_33_4_pct_flags_breach():
    clean, dlq = validate_event_payload(
        _base_purchase(
            offer_id="B2G1",
            items=[{"sku": "MX-SHMP-200", "qty": 3, "unit_price_inr": 555.0}],
            cart_value_inr=1665.0,
            discount_inr=680.0,  # 40.8% -> exceeds B2G1 33.4% cap!
            stacked_flag=False,
        )
    )
    assert dlq is None
    assert clean is not None
    assert clean["policy_breach_flag"] is True
    assert clean["breach_reason"] == "COUPON_STACK_BREACH"
