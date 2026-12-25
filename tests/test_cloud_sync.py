"""Unit tests for optional REST cloud publishers (zero network calls)."""

from __future__ import annotations

import io
import json
import urllib.request

from offerpulse.cloud_sync import cloud_sync_status, push_events_to_cloud


class _DummyResp(io.BytesIO):
    def __init__(self, body: bytes = b"", status: int = 200) -> None:
        super().__init__(body)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_cloud_sync_disabled_by_default(monkeypatch):
    for var in (
        "DATABRICKS_HOST",
        "DATABRICKS_TOKEN",
        "DATABRICKS_JOB_ID",
        "AZURE_STORAGE_SAS_URL",
        "AIRFLOW_API_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    st = cloud_sync_status()
    assert st["databricks_enabled"] is False
    assert st["azure_adls_enabled"] is False
    assert st["airflow_enabled"] is False

    res = push_events_to_cloud([{"event_id": "e1"}], label="ORD-TEST")
    assert res["enabled"] is False
    assert res["databricks"]["status"] == "skipped"
    assert res["azure_adls"]["status"] == "skipped"
    assert res["airflow"]["status"] == "skipped"


def test_cloud_sync_uploads_databricks_and_azure_without_leaking_secrets(monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "example.cloud.databricks.com")
    monkeypatch.setenv("DATABRICKS_TOKEN", "secret-token-should-not-appear")
    monkeypatch.setenv("DATABRICKS_JOB_ID", "42")
    monkeypatch.setenv("AZURE_STORAGE_SAS_URL", "https://acct.blob.core.windows.net/landing?sv=2022&sig=SECRET")
    monkeypatch.setenv("AIRFLOW_API_URL", "http://127.0.0.1:8080")
    monkeypatch.setenv("AIRFLOW_PASSWORD", "af-secret-pwd")

    calls: list[tuple[str, str, dict[str, str]]] = []

    def fake_urlopen(req, timeout=20):
        calls.append((req.get_method(), req.full_url, dict(req.header_items())))
        if "/jobs/run-now" in req.full_url:
            return _DummyResp(json.dumps({"run_id": 999}).encode("utf-8"), status=200)
        if "/dagRuns" in req.full_url:
            return _DummyResp(json.dumps({"dag_run_id": "manual__api_1"}).encode("utf-8"), status=200)
        return _DummyResp(b"", status=201)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    res = push_events_to_cloud([{"event_id": "e1", "order_id": "ORD-1"}], label="ORD-1/bad")
    assert res["enabled"] is True
    assert res["databricks"]["status"] == "uploaded"
    assert res["databricks"]["job_run_id"] == 999
    assert res["azure_adls"]["status"] == "uploaded"
    assert res["airflow"]["status"] == "triggered"
    assert res["airflow"]["dag_run_id"] == "manual__api_1"
    assert "secret-token" not in json.dumps(res)
    assert "SECRET" not in json.dumps(res)
    assert "af-secret-pwd" not in json.dumps(res)

    assert len(calls) == 4
    assert calls[0][0] == "PUT" and "/api/2.0/fs/files/Volumes/offerpulse_dev/landing/events/live_ORD-1_bad.jsonl" in calls[0][1]
    assert calls[1][0] == "POST" and "/api/2.1/jobs/run-now" in calls[1][1]
    assert calls[2][0] == "PUT" and "/shopify_web/events/live_ORD-1_bad.jsonl?sv=2022&sig=SECRET" in calls[2][1]
    assert calls[3][0] == "POST" and "/api/v1/dags/offerpulse_e2e_dag/dagRuns" in calls[3][1]
