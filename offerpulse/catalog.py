"""D2C haircare SKU catalog, offer mechanics (with SCD2 metadata), and creator codes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    subtitle: str
    category: str
    role: str              # hero_entry | staple | bundle | styling
    mrp_inr: float
    cogs_inr: float
    volume_label: str
    accent_hex: str
    hair_types: str
    rating: float
    art_kind: str          # stick | bottle | jar | tube | duo | kit
    gst_rate: float = 0.18 # India GST 2.0 (Sept 2025): HSN 3305 shampoo = 5%, styling/care = 18%


PRODUCTS: list[Product] = [
    Product(
        sku="MX-FLY-STICK",
        name="On-The-Fly Finishing Stick",
        subtitle="Non-greasy flyaway tamer with castor & camellia wax",
        category="Finishing",
        role="hero_entry",
        mrp_inr=495.0,
        cogs_inr=148.0,
        volume_label="15 ml",
        accent_hex="#EBFC68",
        hair_types="All textures",
        rating=4.8,
        art_kind="stick",
    ),
    Product(
        sku="MX-SHMP-200",
        name="Gentle Cleansing Shampoo",
        subtitle="Sulfate-free lather built for hard water & humid days",
        category="Wash",
        role="staple",
        mrp_inr=555.0,
        cogs_inr=166.0,
        volume_label="200 ml",
        accent_hex="#B9C2DE",
        hair_types="2A–4A",
        rating=4.7,
        art_kind="bottle",
        gst_rate=0.05,  # HSN 3305 shampoo cut to 5% under India GST 2.0 (Sept 22, 2025)
    ),
    Product(
        sku="MX-CURL-120",
        name="Super Defining Curl Cream",
        subtitle="Weightless clump definition with zero crunch",
        category="Style",
        role="staple",
        mrp_inr=625.0,
        cogs_inr=188.0,
        volume_label="120 ml",
        accent_hex="#EBFC68",
        hair_types="2B–3C",
        rating=4.9,
        art_kind="tube",
    ),
    Product(
        sku="MX-LVIN-150",
        name="Featherlight Leave-In",
        subtitle="Frizz shield & slip detangler with babassu oil",
        category="Care",
        role="staple",
        mrp_inr=545.0,
        cogs_inr=164.0,
        volume_label="150 ml",
        accent_hex="#C9E4CA",
        hair_types="1C–3C",
        rating=4.7,
        art_kind="bottle",
        gst_rate=0.05,  # HSN 3305 shampoo cut to 5% under India GST 2.0 (Sept 22, 2025)
    ),
    Product(
        sku="MX-SGEL-100",
        name="Flexi Hold Serum Gel",
        subtitle="Cast-free humidity lock for bouncy day-3 waves",
        category="Style",
        role="styling",
        mrp_inr=575.0,
        cogs_inr=172.0,
        volume_label="100 ml",
        accent_hex="#B9C2DE",
        hair_types="2A–3C",
        rating=4.6,
        art_kind="tube",
    ),
    Product(
        sku="MX-WAX-075",
        name="The Headliner Wax Stick",
        subtitle="Sleek bun & edge control that washes out cleanly",
        category="Finishing",
        role="styling",
        mrp_inr=899.0,
        cogs_inr=269.0,
        volume_label="75 g",
        accent_hex="#1C1C1C",
        hair_types="All textures",
        rating=4.8,
        art_kind="stick",
    ),
    Product(
        sku="MX-TRIO-TRV",
        name="Travel Curl Essentials Trio",
        subtitle="Mini shampoo + leave-in + curl cream starter pack",
        category="Bundle",
        role="bundle",
        mrp_inr=899.0,
        cogs_inr=285.0,
        volume_label="3 × 50 ml",
        accent_hex="#F7D6E0",
        hair_types="2A–3C",
        rating=4.9,
        art_kind="duo",
    ),
    Product(
        sku="MX-KIT-4STP",
        name="Full 4-Step Routine Kit",
        subtitle="Cleanse, condition, define & seal — built for monsoon",
        category="Bundle",
        role="bundle",
        mrp_inr=1995.0,
        cogs_inr=598.0,
        volume_label="4 Full Sizes",
        accent_hex="#EBFC68",
        hair_types="2A–4A",
        rating=4.9,
        art_kind="kit",
    ),
]

PRODUCT_BY_SKU: dict[str, Product] = {p.sku: p for p in PRODUCTS}

CREATOR_CODES: list[dict[str, Any]] = [
    {
        "creator_code": "NONE",
        "creator_handle": "direct_organic",
        "platform": "direct",
        "tier": "none",
        "commission_rate": 0.0,
        "hook_style": "organic_site",
    },
    {
        "creator_code": "REEL25",
        "creator_handle": "@curlsbyaanya",
        "platform": "instagram",
        "tier": "macro",
        "commission_rate": 0.10,
        "hook_style": "flash_deal_unboxing",
    },
    {
        "creator_code": "WAVES15",
        "creator_handle": "@ritikawaves",
        "platform": "instagram",
        "tier": "micro",
        "commission_rate": 0.08,
        "hook_style": "humidity_routine_demo",
    },
    {
        "creator_code": "MINIWITHME",
        "creator_handle": "@devikacurlclub",
        "platform": "youtube",
        "tier": "mid",
        "commission_rate": 0.07,
        "hook_style": "flyaway_wear_test",
    },
]

CREATOR_BY_CODE: dict[str, dict[str, Any]] = {c["creator_code"]: c for c in CREATOR_CODES}


def default_offers() -> list[dict[str, Any]]:
    """Initial offer catalog seeded into Bronze & tracked via dbt SCD Type 2 snapshot."""
    ts = "2026-12-10T00:00:00+00:00"
    return [
        {
            "offer_id": "NO_DISCOUNT",
            "offer_code": "FULLPRICE",
            "label": "No Discount (Holdout)",
            "badge": "Control",
            "mechanic": "control",
            "discount_pct": 0.0,
            "flat_off_inr": 0.0,
            "min_cart_inr": 0.0,
            "max_allowed_discount_pct": 0.30,
            "free_gift_sku": None,
            "free_gift_cogs_inr": 0.0,
            "free_gift_mrp_inr": 0.0,
            "bundle_n_buy": 0,
            "bundle_n_free": 0,
            "creator_code": "NONE",
            "commission_rate": 0.0,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "Baseline holdout control for incremental uplift",
        },
        {
            "offer_id": "PCT_15",
            "offer_code": "GLOW15",
            "label": "15% Off Sitewide",
            "badge": "15% OFF",
            "mechanic": "percent",
            "discount_pct": 0.15,
            "flat_off_inr": 0.0,
            "min_cart_inr": 499.0,
            "max_allowed_discount_pct": 0.30,
            "free_gift_sku": None,
            "free_gift_cogs_inr": 0.0,
            "free_gift_mrp_inr": 0.0,
            "bundle_n_buy": 0,
            "bundle_n_free": 0,
            "creator_code": "WAVES15",
            "commission_rate": 0.08,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "Initial launch percent-off promo",
        },
        {
            "offer_id": "FLAT_200",
            "offer_code": "SAVE200",
            "label": "₹200 Off Orders ₹899+",
            "badge": "₹200 OFF",
            "mechanic": "flat",
            "discount_pct": 0.0,
            "flat_off_inr": 200.0,
            "min_cart_inr": 899.0,
            "max_allowed_discount_pct": 0.30,
            "free_gift_sku": None,
            "free_gift_cogs_inr": 0.0,
            "free_gift_mrp_inr": 0.0,
            "bundle_n_buy": 0,
            "bundle_n_free": 0,
            "creator_code": "NONE",
            "commission_rate": 0.0,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "AOV threshold flat rupee discount",
        },
        {
            "offer_id": "FREE_MINI",
            "offer_code": "FREEMINI",
            "label": "Free Mini Flyaway Stick ≥ ₹799",
            "badge": "FREE GIFT",
            "mechanic": "free_gift",
            "discount_pct": 0.0,
            "flat_off_inr": 0.0,
            "min_cart_inr": 799.0,
            "max_allowed_discount_pct": 0.30,
            "free_gift_sku": "MX-FLY-MINI",
            "free_gift_cogs_inr": 62.0,
            "free_gift_mrp_inr": 249.0,
            "bundle_n_buy": 0,
            "bundle_n_free": 0,
            "creator_code": "MINIWITHME",
            "commission_rate": 0.07,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "Low-COGS high-perceived-value trial gift",
        },
        {
            "offer_id": "B2G1",
            "offer_code": "CURLTRIO",
            "label": "Buy 2 Get 1 Free (Min 3 Units)",
            "badge": "B2G1",
            "mechanic": "b2g1",
            "discount_pct": 0.0,
            "flat_off_inr": 0.0,
            "min_cart_inr": 1000.0,
            # Buy 2 Get 1 Free on 3 identical SKUs mathematically equals 33.33% off — legitimate!
            "max_allowed_discount_pct": 0.334,
            "free_gift_sku": None,
            "free_gift_cogs_inr": 0.0,
            "free_gift_mrp_inr": 0.0,
            "bundle_n_buy": 2,
            "bundle_n_free": 1,
            "creator_code": "NONE",
            "commission_rate": 0.0,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "Volume bundle promo for routine adoption",
        },
        {
            "offer_id": "CREATOR_25",
            "offer_code": "REEL25",
            "label": "Creator Flash 25% Off",
            "badge": "CREATOR 25%",
            "mechanic": "percent",
            "discount_pct": 0.25,
            "flat_off_inr": 0.0,
            "min_cart_inr": 0.0,
            "max_allowed_discount_pct": 0.30,
            "free_gift_sku": None,
            "free_gift_cogs_inr": 0.0,
            "free_gift_mrp_inr": 0.0,
            "bundle_n_buy": 0,
            "bundle_n_free": 0,
            "creator_code": "REEL25",
            "commission_rate": 0.10,
            "is_active": True,
            "version": 1,
            "updated_at": ts,
            "updated_by": "seed",
            "change_reason": "Aggressive macro-influencer acquisition code",
        },
    ]


def compute_offer_discount(
    offer: dict[str, Any],
    items: list[dict[str, Any]],
    stacked_extra_pct: float = 0.0,
) -> dict[str, float]:
    """Compute gross subtotal, discount INR, free gift COGS, effective discount %, eligibility."""
    unit_prices: list[float] = []
    gross_subtotal = 0.0
    base_cogs = 0.0
    total_qty = 0
    for it in items:
        prod = PRODUCT_BY_SKU[it["sku"]]
        qty = int(it["qty"])
        gross_subtotal += prod.mrp_inr * qty
        base_cogs += prod.cogs_inr * qty
        total_qty += qty
        unit_prices.extend([prod.mrp_inr] * qty)

    eligible = gross_subtotal >= float(offer.get("min_cart_inr", 0.0))
    discount_inr = 0.0
    gift_cogs_inr = 0.0
    gift_mrp_inr = 0.0
    mechanic = offer["mechanic"]

    if eligible:
        if mechanic == "percent":
            discount_inr = gross_subtotal * float(offer.get("discount_pct", 0.0))
        elif mechanic == "flat":
            discount_inr = min(float(offer.get("flat_off_inr", 0.0)), gross_subtotal * 0.6)
        elif mechanic == "free_gift":
            gift_cogs_inr = float(offer.get("free_gift_cogs_inr", 0.0))
            gift_mrp_inr = float(offer.get("free_gift_mrp_inr", 0.0))
        elif mechanic == "b2g1" and total_qty >= 3:
            unit_prices.sort()
            free_count = total_qty // 3
            discount_inr = sum(unit_prices[:free_count])

    if stacked_extra_pct > 0:
        # Simulates accidental coupon-stacking bug (additive over MRP!)
        discount_inr += gross_subtotal * stacked_extra_pct

    discount_inr = round(min(discount_inr, gross_subtotal), 2)
    effective_discount_pct = round(
        (discount_inr / gross_subtotal) if gross_subtotal > 0 else 0.0, 4
    )
    return {
        "gross_subtotal_inr": round(gross_subtotal, 2),
        "base_cogs_inr": round(base_cogs, 2),
        "discount_inr": discount_inr,
        "gift_cogs_inr": round(gift_cogs_inr, 2),
        "gift_mrp_inr": round(gift_mrp_inr, 2),
        "effective_discount_pct": effective_discount_pct,
        "eligible": 1.0 if eligible else 0.0,
        "total_qty": float(total_qty),
    }


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
