"""Optional automated REST publishers to Databricks Unity Catalog Volumes & Azure ADLS Gen2.

100% opt-in via environment variables (zero secrets committed, disabled on public Render demo):
  - Databricks Files API (`PUT /api/2.0/fs/files/Volumes/...`):
      DATABRICKS_HOST, DATABRICKS_TOKEN, [DATABRICKS_VOLUME_PATH], [DATABRICKS_JOB_ID]
  - Azure Blob / ADLS Gen2 REST API (`PUT ...?sv=...` with a container-scoped SAS URL):
      AZURE_STORAGE_SAS_URL, [AZURE_STORAGE_PREFIX=shopify_web/events]
  - Apache Airflow REST API (`POST /api/v1/dags/{dag_id}/dagRuns`):
      AIRFLOW_API_URL, [AIRFLOW_USERNAME=admin], [AIRFLOW_PASSWORD=admin], [AIRFLOW_DAG_ID=offerpulse_e2e_dag]

Never logs or returns tokens, keys, passwords, or SAS query strings.
"""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any


def _safe_label(label: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", label.strip())
    return cleaned[:64] or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def _norm_host(host: str) -> str:
    h = host.strip().rstrip("/")
    if not h.startswith(("https://", "http://")):
        h = f"https://{h}"
    return h


def _to_jsonl_bytes(events: list[dict[str, Any]]) -> bytes:
    lines = [json.dumps(ev, default=str) for ev in events]
    return ("\n".join(lines) + "\n").encode("utf-8")


def cloud_sync_status() -> dict[str, Any]:
    """Boolean configuration readout (never exposes secret values)."""
    dbx_ready = bool(os.getenv("DATABRICKS_HOST") and os.getenv("DATABRICKS_TOKEN"))
    az_ready = bool(os.getenv("AZURE_STORAGE_SAS_URL"))
    af_ready = bool(os.getenv("AIRFLOW_API_URL"))
    return {
        "databricks_enabled": dbx_ready,
        "databricks_volume": os.getenv("DATABRICKS_VOLUME_PATH", "/Volumes/offerpulse_dev/landing/events"),
        "databricks_job_trigger": bool(dbx_ready and os.getenv("DATABRICKS_JOB_ID")),
        "azure_adls_enabled": az_ready,
        "azure_prefix": os.getenv("AZURE_STORAGE_PREFIX", "shopify_web/events"),
        "airflow_enabled": af_ready,
        "airflow_dag_id": os.getenv("AIRFLOW_DAG_ID", "offerpulse_e2e_dag"),
    }


def _upload_databricks(payload: bytes, filename: str) -> dict[str, Any]:
    host = os.getenv("DATABRICKS_HOST", "").strip()
    token = os.getenv("DATABRICKS_TOKEN", "").strip()
    if not host or not token:
        return {"status": "skipped", "reason": "DATABRICKS_HOST/DATABRICKS_TOKEN not set"}

    base = _norm_host(host)
    volume = "/" + os.getenv("DATABRICKS_VOLUME_PATH", "/Volumes/offerpulse_dev/landing/events").strip("/")
    remote_path = f"{volume}/{filename}"
    url = f"{base}/api/2.0/fs/files{remote_path}?overwrite=true"

    req = urllib.request.Request(
        url,
        data=payload,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            out: dict[str, Any] = {
                "status": "uploaded",
                "http_status": resp.status,
                "remote_path": remote_path,
                "bytes": len(payload),
            }
    except urllib.error.HTTPError as exc:
        return {"status": "error", "http_status": exc.code, "reason": exc.reason}
    except urllib.error.URLError as exc:
        return {"status": "error", "reason": f"URLError: {exc.reason}"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "reason": type(exc).__name__}

    job_id_raw = os.getenv("DATABRICKS_JOB_ID", "").strip()
    if job_id_raw:
        try:
            job_body = json.dumps({"job_id": int(job_id_raw)}).encode("utf-8")
            jreq = urllib.request.Request(
                f"{base}/api/2.1/jobs/run-now",
                data=job_body,
                method="POST",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(jreq, timeout=20) as jresp:
                jdata = json.loads(jresp.read().decode("utf-8") or "{}")
                out["job_run_id"] = jdata.get("run_id")
                out["job_http_status"] = jresp.status
        except urllib.error.HTTPError as exc:
            out["job_error"] = f"HTTP {exc.code} {exc.reason}"
        except Exception as exc:  # noqa: BLE001
            out["job_error"] = type(exc).__name__

    return out


def _upload_azure_adls(payload: bytes, filename: str) -> dict[str, Any]:
    sas_url = os.getenv("AZURE_STORAGE_SAS_URL", "").strip()
    if not sas_url:
        return {"status": "skipped", "reason": "AZURE_STORAGE_SAS_URL not set"}
    if "?" not in sas_url:
        return {"status": "error", "reason": "AZURE_STORAGE_SAS_URL must include '?sv=...' query string"}

    base, query = sas_url.split("?", 1)
    prefix = os.getenv("AZURE_STORAGE_PREFIX", "shopify_web/events").strip("/")
    blob_path = f"{prefix}/{filename}" if prefix else filename
    url = f"{base.rstrip('/')}/{blob_path}?{query}"

    req = urllib.request.Request(
        url,
        data=payload,
        method="PUT",
        headers={
            "x-ms-blob-type": "BlockBlob",
            "Content-Type": "application/x-ndjson",
            "Content-Length": str(len(payload)),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return {
                "status": "uploaded",
                "http_status": resp.status,
                "blob_path": blob_path,
                "bytes": len(payload),
            }
    except urllib.error.HTTPError as exc:
        return {"status": "error", "http_status": exc.code, "reason": exc.reason}
    except urllib.error.URLError as exc:
        return {"status": "error", "reason": f"URLError: {exc.reason}"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "reason": type(exc).__name__}


def _trigger_airflow(label: str) -> dict[str, Any]:
    api_url = os.getenv("AIRFLOW_API_URL", "").strip().rstrip("/")
    if not api_url:
        return {"status": "skipped", "reason": "AIRFLOW_API_URL not set"}

    dag_id = os.getenv("AIRFLOW_DAG_ID", "offerpulse_e2e_dag").strip() or "offerpulse_e2e_dag"
    user = os.getenv("AIRFLOW_USERNAME", "admin")
    pwd = os.getenv("AIRFLOW_PASSWORD", "admin")
    basic = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")
    body = json.dumps(
        {"conf": {"source": "storefront_lab", "label": _safe_label(label)}}
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{api_url}/api/v1/dags/{dag_id}/dagRuns",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
            return {
                "status": "triggered",
                "http_status": resp.status,
                "dag_id": dag_id,
                "dag_run_id": data.get("dag_run_id"),
            }
    except urllib.error.HTTPError as exc:
        return {"status": "error", "http_status": exc.code, "reason": exc.reason}
    except urllib.error.URLError as exc:
        return {"status": "error", "reason": f"URLError: {exc.reason}"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "reason": type(exc).__name__}


def push_events_to_cloud(events: list[dict[str, Any]], label: str) -> dict[str, Any]:
    """Push a batch of events to any configured cloud/orchestration destination (safe no-op if unconfigured)."""
    status = cloud_sync_status()
    if not (status["databricks_enabled"] or status["azure_adls_enabled"] or status["airflow_enabled"]):
        return {
            "enabled": False,
            "databricks": {"status": "skipped"},
            "azure_adls": {"status": "skipped"},
            "airflow": {"status": "skipped"},
        }
    return push_jsonl_bytes_to_cloud(_to_jsonl_bytes(events), f"live_{_safe_label(label)}.jsonl", label=label)


def push_jsonl_bytes_to_cloud(payload: bytes, filename: str, label: str | None = None) -> dict[str, Any]:
    """Upload raw JSONL bytes to Databricks Volume and/or ADLS Gen2 container, and optionally trigger Airflow."""
    dbx = _upload_databricks(payload, filename)
    az = _upload_azure_adls(payload, filename)
    af = _trigger_airflow(label or filename)
    return {
        "enabled": True,
        "filename": filename,
        "databricks": dbx,
        "azure_adls": az,
        "airflow": af,
    }
