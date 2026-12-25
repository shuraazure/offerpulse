"""Push any local JSONL event file to Databricks Unity Catalog Volume &/or Azure ADLS Gen2 via REST API.

Replaces manual portal uploads! Reads credentials strictly from environment variables:
  Databricks: $env:DATABRICKS_HOST, $env:DATABRICKS_TOKEN, [optional] $env:DATABRICKS_JOB_ID
  Azure ADLS: $env:AZURE_STORAGE_SAS_URL (container SAS URL for 'landing')

Usage:
  python scripts/push_to_cloud.py
  python scripts/push_to_cloud.py --file data/my_live_order.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from offerpulse.cloud_sync import cloud_sync_status, push_jsonl_bytes_to_cloud  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload JSONL events to Databricks Volume & ADLS Gen2 via API")
    parser.add_argument("--file", default=str(ROOT / "data" / "my_live_order.jsonl"), help="Path to JSONL file")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}")
        raise SystemExit(1)

    status = cloud_sync_status()
    if not status["databricks_enabled"] and not status["azure_adls_enabled"]:
        print("No cloud env vars set. Set DATABRICKS_HOST + DATABRICKS_TOKEN and/or AZURE_STORAGE_SAS_URL.")
        raise SystemExit(1)

    payload = path.read_bytes()
    result = push_jsonl_bytes_to_cloud(payload, path.name)
    print(json.dumps(result, indent=2))

    had_error = any(
        result.get(k, {}).get("status") == "error" for k in ("databricks", "azure_adls")
    )
    if had_error:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
