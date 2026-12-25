"""Pydantic v2 schema contracts separating Technical Quarantine (DLQ) from Policy Anomalies.

Design rule (Staff DE boundary):
- **Technical DLQ (`bronze.dlq`)** is ONLY for structurally unprocessable or non-human events:
  schema drift, missing keys, invalid amounts, corrupt timestamps, bot-speed (<50ms) dwell.
- **Real financial transactions (`purchase`)** that violate a business policy (e.g., >30%
  stacked coupon bug or late-arriving unknown SKU) MUST STILL flow into Silver/Gold so
  Finance P&L reconciles with payment/ERP settlements! They are stamped with
  `policy_breach_flag = True` / `is_unknown_sku = True`, surfaced in `mart_ops_anomalies`,
  and excluded from bandit training — never dropped from revenue/margin accounting.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from offerpulse.catalog import PRODUCT_BY_SKU, default_offers
from offerpulse.config import MAX_ALLOWED_DISCOUNT_PCT

OFFER_MAX_DISCOUNT_BY_ID: dict[str, float] = {
    o["offer_id"]: float(o.get("max_allowed_discount_pct", MAX_ALLOWED_DISCOUNT_PCT))
    for o in default_offers()
}

EventType = Literal[
    "page_view",
    "pdp_view",
    "offer_hover",
    "offer_toggle",
    "add_to_cart",
    "apply_code",
    "apply_code_failed",
    "checkout_start",
    "abandon_cart",
    "purchase",
    "rto_update",
]

ChannelType = Literal["d2c_web", "instagram_inapp", "youtube_bio", "whatsapp_retarget"]
DeviceType = Literal["mobile_ios", "mobile_android", "desktop"]
PaymentMode = Literal["prepaid", "cod"]
CustomerSegment = Literal["persuadable", "sure_thing", "bargain_hunter", "routine_loyalist"]
HoverElement = Literal["badge", "coupon_drawer", "min_cart_bar", "pdp_price"]
InteractionMode = Literal["desktop_hover", "mobile_viewport"]


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str = Field(min_length=2, max_length=64)
    qty: int = Field(ge=1, le=20)
    unit_price_inr: float = Field(gt=0, le=50000)


class ClickEventContract(BaseModel):
    """Strict ingestion contract enforced before promoting events from Bronze -> Silver."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=6, max_length=64)
    event_ts: datetime
    customer_id: str = Field(min_length=3, max_length=64)
    session_hint: str = Field(min_length=2, max_length=64)
    event_type: EventType
    channel: ChannelType = "d2c_web"
    device: DeviceType = "mobile_android"
    city_tier: Literal["metro", "tier2", "tier3"] = "metro"
    segment_truth: CustomerSegment | None = None
    is_new_customer: bool = True
    sku: str | None = None
    offer_id: str = "NO_DISCOUNT"
    promo_code_entered: str | None = None
    cart_value_inr: float = Field(default=0.0, ge=0.0, le=100000.0)
    order_id: str | None = None
    payment_mode: PaymentMode | None = None
    items: list[LineItem] | None = None
    discount_inr: float = Field(default=0.0, ge=0.0, le=100000.0)
    gift_cogs_inr: float = Field(default=0.0, ge=0.0, le=100000.0)
    stacked_flag: bool = False
    rto_status: Literal["delivered", "rto"] | None = None
    repeat_30d: bool | None = None
    dwell_ms: int | None = Field(default=None, ge=0, le=600_000)
    hover_element: HoverElement | None = None
    from_offer_id: str | None = None
    interaction_mode: InteractionMode | None = None
    source_system: str = "web_sdk_v2"
    schema_version: str = "1.2"

    # Server-stamped business-policy anomaly flags (do NOT silently drop real orders!)
    policy_breach_flag: bool = False
    breach_reason: str | None = None
    is_unknown_sku: bool = False

    @field_validator("event_type")
    @classmethod
    def _noop(cls, v: EventType) -> EventType:
        return v


def validate_event_payload(raw: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Validate a raw JSON event.

    Returns:
      - ``(clean_event, None)`` for structurally valid events (real purchases violating
        business policy stay in the financial stream tagged with ``policy_breach_flag`` /
        ``is_unknown_sku``).
      - ``(None, dlq_record)`` ONLY for unprocessable payloads, non-purchase unknown SKUs,
        or non-human bot-speed dwell anomalies (<50ms).
    """
    raw_event_id = str(raw.get("event_id") or "MISSING_ID")
    try:
        parsed = ClickEventContract.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(x) for x in first.get("loc", [])) or "payload"
        err_type = first.get("type", "validation_error")
        if err_type == "extra_forbidden":
            reason = "SCHEMA_DRIFT"
        elif "cart_value_inr" in field or "discount_inr" in field or "unit_price_inr" in field:
            reason = "INVALID_AMOUNT"
        elif "event_type" in field:
            reason = "INVALID_EVENT_TYPE"
        else:
            reason = "SCHEMA_VIOLATION"
        return None, {
            "dlq_id": f"dlq_{raw_event_id}_{reason}",
            "event_id": raw_event_id,
            "reason_code": reason,
            "error_detail": f"{field}: {first.get('msg', 'invalid')}",
            "raw_payload": raw,
        }

    # Technical timestamp sanity check
    if parsed.event_ts.year < 2024 or parsed.event_ts.year > 2030:
        return None, {
            "dlq_id": f"dlq_{parsed.event_id}_BAD_TIMESTAMP",
            "event_id": parsed.event_id,
            "reason_code": "BAD_TIMESTAMP",
            "error_detail": f"Event timestamp out of range: {parsed.event_ts.isoformat()}",
            "raw_payload": raw,
        }

    # Non-human bot/scraper hover speed -> Technical DLQ
    if parsed.event_type == "offer_hover" and parsed.dwell_ms is not None and parsed.dwell_ms < 50:
        return None, {
            "dlq_id": f"dlq_{parsed.event_id}_BOT_SPEED_ANOMALY",
            "event_id": parsed.event_id,
            "reason_code": "BOT_SPEED_ANOMALY",
            "error_detail": f"Offer hover dwell {parsed.dwell_ms}ms < 50ms human threshold (bot/scraper signature)",
            "raw_payload": raw,
        }

    # Unknown SKU: quarantine click noise, BUT keep real purchases via late-arriving dim pattern!
    unknown_sku_detected = (
        (parsed.sku is not None and parsed.sku not in PRODUCT_BY_SKU)
        or any(it.sku not in PRODUCT_BY_SKU for it in (parsed.items or []))
    )
    if unknown_sku_detected and parsed.event_type != "purchase":
        return None, {
            "dlq_id": f"dlq_{parsed.event_id}_UNKNOWN_SKU",
            "event_id": parsed.event_id,
            "reason_code": "UNKNOWN_SKU",
            "error_detail": f"Non-purchase event referenced unknown SKU: {parsed.sku}",
            "raw_payload": raw,
        }

    policy_breach = False
    breach_reasons: list[str] = []

    if parsed.event_type == "purchase":
        if not parsed.order_id or not parsed.items:
            return None, {
                "dlq_id": f"dlq_{parsed.event_id}_INCOMPLETE_PURCHASE",
                "event_id": parsed.event_id,
                "reason_code": "INCOMPLETE_PURCHASE",
                "error_detail": "Purchase event missing order_id or line items",
                "raw_payload": raw,
            }
        gross = sum(i.unit_price_inr * i.qty for i in parsed.items)
        if gross <= 0:
            return None, {
                "dlq_id": f"dlq_{parsed.event_id}_ZERO_GROSS",
                "event_id": parsed.event_id,
                "reason_code": "INVALID_AMOUNT",
                "error_detail": "Order gross subtotal must be > 0",
                "raw_payload": raw,
            }
        eff_disc = parsed.discount_inr / gross
        # Offer-aware ceiling: e.g. B2G1 = 33.4% (3 identical items = 1/3 off), others = 30.0%
        allowed_cap = OFFER_MAX_DISCOUNT_BY_ID.get(parsed.offer_id, MAX_ALLOWED_DISCOUNT_PCT)
        if parsed.stacked_flag or eff_disc > allowed_cap + 1e-6:
            policy_breach = True
            breach_reasons.append("COUPON_STACK_BREACH")
        if unknown_sku_detected:
            policy_breach = True
            breach_reasons.append("UNKNOWN_SKU_PURCHASE")

    if parsed.event_type == "rto_update" and (not parsed.order_id or not parsed.rto_status):
        return None, {
            "dlq_id": f"dlq_{parsed.event_id}_INVALID_RTO",
            "event_id": parsed.event_id,
            "reason_code": "INVALID_RTO_UPDATE",
            "error_detail": "rto_update requires order_id and rto_status",
            "raw_payload": raw,
        }

    clean = parsed.model_dump(mode="json")
    clean["policy_breach_flag"] = policy_breach
    clean["breach_reason"] = "|".join(breach_reasons) if breach_reasons else None
    clean["is_unknown_sku"] = bool(unknown_sku_detected and parsed.event_type == "purchase")
    return clean, None
