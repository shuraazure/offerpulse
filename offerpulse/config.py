"""Central configuration and Indian D2C unit-economics constants."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("OFFERPULSE_DATA_DIR", str(BASE_DIR / "data")))
LAKEHOUSE_DIR = DATA_DIR / "lakehouse"
BRONZE_DIR = LAKEHOUSE_DIR / "bronze"
SILVER_DIR = LAKEHOUSE_DIR / "silver"
DUCKDB_PATH = Path(os.getenv("OFFERPULSE_DUCKDB_PATH", str(DATA_DIR / "offerpulse.duckdb")))
DBT_DIR = BASE_DIR / "dbt_offerpulse"
DBT_PROFILES_DIR = DATA_DIR / "dbt_profiles"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

# Ensure data directories exist lazily when used
def ensure_dirs() -> None:
    for d in (DATA_DIR, LAKEHOUSE_DIR, BRONZE_DIR, SILVER_DIR, DBT_PROFILES_DIR):
        d.mkdir(parents=True, exist_ok=True)


# Guardrail & Pipeline Parameters
MAX_ALLOWED_DISCOUNT_PCT = 0.30          # Hard stacking breach threshold (>30% effective off)
REWARD_MATURITY_HOURS = 120              # 5-day RTO maturity gate preventing delayed-feedback bandit bias
SESSION_TIMEOUT_MINUTES = 30             # Standard web session inactivity gap
FRICTION_COUPON_RETRY_THRESHOLD = 2      # Failed promo retries before flagging "coupon hunter"
DEFAULT_SEED_SESSIONS = 1800             # Rich initial synthetic history (~8k+ events, ~450+ orders)
DEFAULT_RANDOM_SEED = 42

# Indian D2C Unit Economics (INR)
FORWARD_SHIPPING_INR = 68.0
COD_HANDLING_FEE_INR = 32.0
PREPAID_PG_FEE_RATE = 0.02               # 2.0% Razorpay/Cashfree blended fee
RTO_REVERSE_SHIPPING_INR = 78.0
RTO_DAMAGE_WRITEOFF_INR = 28.0
FREE_SHIPPING_THRESHOLD_INR = 699.0
CUSTOMER_SHIPPING_CHARGE_INR = 59.0
GST_INCLUSIVE_DIVISOR = 1.18             # 18% GST on beauty/haircare (prices are GST-inclusive)

# Ground-truth notice shown transparently across UI, API, and docs
DATA_DISCLAIMER = (
    "Synthetic D2C clickstream simulator modeled after Indian textured-haircare unit economics "
    "(independent portfolio project, not affiliated with Moxie Beauty). "
    "Hidden customer segments let OfferPulse benchmark uplift & bandit convergence against ground truth."
)
