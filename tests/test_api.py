"""FastAPI endpoint smoke tests (uses live bootstrapped store)."""

from fastapi.testclient import TestClient

from offerpulse.api import app


def test_api_health_and_core_endpoints():
    with TestClient(app) as client:
        assert client.get("/api/health").json()["status"] == "ok"

        cat = client.get("/api/catalog").json()
        assert len(cat["products"]) == 8
        assert len(cat["offers"]) == 6

        ov = client.get("/api/overview").json()
        assert ov["kpis"]["total_sessions"] > 0
        assert ov["kpis"]["total_orders"] > 0
        assert len(ov["by_offer"]) == 6
        assert ov["tests_summary"]["failed"] == 0

        wd = client.get("/api/watchdog").json()
        assert len(wd["delta_tables"]) == 3
        assert len(wd["scd2_history"]) >= 6
        assert "ops_anomalies" in wd

        assert ov["kpis"]["total_gst_inr"] > 0
        assert "contextual_buckets" in ov["bandit"]
        assert len(ov["bandit"]["contextual_buckets"]) == 4

        ln = client.get("/api/lineage").json()
        assert ln["has_manifest"] is True
        assert len(ln["nodes"]) >= 12

        tm = client.get("/api/timing").json()
        assert tm["summary"]["tracked_sessions"] > 0
        assert tm["summary"]["p50_hover_dwell_sec"] > 0
        assert len(tm["by_segment"]) == 4
        assert len(tm["by_hesitation"]) >= 3

        arts = client.get("/api/stack-artifacts").json()
        assert len(arts["artifacts"]) == 8

        cs = client.get("/api/cloud-sync/status").json()
        assert isinstance(cs["databricks_enabled"], bool)
        assert isinstance(cs["azure_adls_enabled"], bool)

        ev = client.get("/api/events/recent?limit=5").json()
        assert ev["count"] == len(ev["events"])
        assert 1 <= ev["count"] <= 5
