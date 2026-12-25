"""FastAPI backend serving OfferPulse APIs + compiled React/Vite SPA on one public URL."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from offerpulse.cloud_sync import cloud_sync_status
from offerpulse.config import BASE_DIR, DATA_DISCLAIMER, FRONTEND_DIST_DIR
from offerpulse.store import store


class SimulateRequest(BaseModel):
    n_sessions: int = Field(default=200, ge=25, le=1000)
    use_bandit_policy: bool = True


class CartLine(BaseModel):
    sku: str
    qty: int = Field(ge=1, le=10)


class CheckoutRequest(BaseModel):
    items: list[CartLine] = Field(min_length=1)
    offer_id: str
    payment_mode: Literal["prepaid", "cod"] = "prepaid"
    stacked_extra_pct: float = Field(default=0.0, ge=0.0, le=0.35)
    simulate_late_rto: bool = False
    customer_segment: Literal["persuadable", "sure_thing", "bargain_hunter", "routine_loyalist"] = "persuadable"
    timing_events: list[dict[str, Any]] = Field(default_factory=list)
    session_started_at: str | None = None


class ChaosRequest(BaseModel):
    kind: Literal["duplicate_retry", "coupon_stack", "schema_drift", "negative_price", "bot_speed", "late_rto"]


class OfferUpdateRequest(BaseModel):
    discount_pct: float | None = Field(default=None, ge=0.0, le=0.30)
    flat_off_inr: float | None = Field(default=None, ge=0.0, le=800.0)
    min_cart_inr: float | None = Field(default=None, ge=0.0, le=5000.0)
    commission_rate: float | None = Field(default=None, ge=0.0, le=0.25)
    is_active: bool | None = None
    change_reason: str = Field(default="Live merchandising tweak", min_length=3, max_length=160)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.bootstrap(force_reset=False)
    yield


app = FastAPI(
    title="OfferPulse API",
    version="0.1.0",
    description=DATA_DISCLAIMER,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "offerpulse", "bootstrapped": store.bootstrapped}


@app.get("/api/cloud-sync/status")
def get_cloud_sync_status() -> dict[str, Any]:
    """Boolean status of optional Databricks/ADLS REST auto-push (never returns secrets)."""
    return cloud_sync_status()


@app.get("/api/events/recent")
def get_recent_events(
    limit: int = 50,
    since: str | None = None,
    event_type: str | None = None,
) -> dict[str, Any]:
    """Read-only producer pull endpoint for ADF/Airflow HTTP connectors."""
    safe_limit = max(1, min(int(limit), 500))
    events = store.get_recent_events(limit=safe_limit, since=since, event_type=event_type)
    return {"count": len(events), "events": events}


@app.get("/api/catalog")
def get_catalog() -> dict[str, Any]:
    return store.get_catalog()


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    return store.get_overview()


@app.get("/api/watchdog")
def get_watchdog() -> dict[str, Any]:
    return store.get_watchdog()


@app.get("/api/lineage")
def get_lineage() -> dict[str, Any]:
    return store.get_lineage()


@app.get("/api/timing")
def get_timing() -> dict[str, Any]:
    return store.get_timing()


@app.get("/api/stack-artifacts")
def get_stack_artifacts() -> dict[str, Any]:
    """Expose snippets of the real Databricks, Airflow, ADF, and dbt files in the repo."""
    files = {
        "databricks_bronze": ("databricks/01_bronze_ingest_dlq.py", "python"),
        "databricks_silver": ("databricks/02_silver_sessionize_merge.py", "python"),
        "dbt_cross_db": ("dbt_offerpulse/macros/cross_db.sql", "sql"),
        "dbt_scd2": ("dbt_offerpulse/snapshots/dim_offer_scd2.sql", "sql"),
        "dbt_margin": ("dbt_offerpulse/models/intermediate/int_orders_reconciled.sql", "sql"),
        "dbt_test_cap": ("dbt_offerpulse/tests/assert_no_coupon_stack_breach.sql", "sql"),
        "airflow_dag": ("airflow/dags/offerpulse_e2e_dag.py", "python"),
        "adf_pipeline": ("infra/adf/pipelines/pl_metadata_driven_d2c_ingest.json", "json"),
    }
    artifacts: list[dict[str, str]] = []
    for key, (rel_path, lang) in files.items():
        p = BASE_DIR / rel_path
        content = p.read_text(encoding="utf-8") if p.exists() else "# File not found"
        artifacts.append({"key": key, "path": rel_path, "language": lang, "content": content})
    return {"artifacts": artifacts}


@app.post("/api/simulate")
def simulate(req: SimulateRequest) -> dict[str, Any]:
    return store.simulate_traffic(n_sessions=req.n_sessions, use_bandit_policy=req.use_bandit_policy)


@app.post("/api/storefront/checkout")
def checkout(req: CheckoutRequest) -> dict[str, Any]:
    try:
        return store.storefront_checkout(
            items=[it.model_dump() for it in req.items],
            offer_id=req.offer_id,
            payment_mode=req.payment_mode,
            stacked_extra_pct=req.stacked_extra_pct,
            simulate_late_rto=req.simulate_late_rto,
            customer_segment=req.customer_segment,
            timing_events=req.timing_events,
            session_started_at=req.session_started_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/chaos")
def inject_chaos(req: ChaosRequest) -> dict[str, Any]:
    try:
        return store.inject_chaos(req.kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/offers/{offer_id}")
def update_offer(offer_id: str, req: OfferUpdateRequest) -> dict[str, Any]:
    try:
        return store.update_offer_scd2(
            offer_id=offer_id,
            discount_pct=req.discount_pct,
            flat_off_inr=req.flat_off_inr,
            min_cart_inr=req.min_cart_inr,
            commission_rate=req.commission_rate,
            is_active=req.is_active,
            change_reason=req.change_reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/reset")
def reset_demo() -> dict[str, Any]:
    return store.bootstrap(force_reset=True)


# Serve built React/Vite SPA if present (single-URL production deployment!)
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        candidate: Path = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST_DIR.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
