"""Runs real dbt-core commands (`snapshot`, `run`, `test`) and parses lineage/results."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from offerpulse.config import DBT_DIR, DBT_PROFILES_DIR, DUCKDB_PATH, ensure_dirs


def _find_dbt_executable() -> str:
    """Prefer dbt inside the current Python environment so we never invoke global dbt-fusion by accident."""
    venv_dir = Path(sys.executable).resolve().parent
    for candidate in (venv_dir / "dbt.exe", venv_dir / "dbt"):
        if candidate.exists():
            return str(candidate)
    found = shutil.which("dbt")
    if found:
        return found
    raise FileNotFoundError("dbt executable not found. Install requirements.txt into the active venv.")


def write_duckdb_profile(duckdb_path: Path | None = None) -> Path:
    ensure_dirs()
    db_file = (duckdb_path or DUCKDB_PATH).resolve()
    profile_path = DBT_PROFILES_DIR / "profiles.yml"
    db_str = str(db_file).replace("\\", "/")
    content = f"""offerpulse:
  target: duckdb
  outputs:
    duckdb:
      type: duckdb
      path: "{db_str}"
      threads: 4
      schema: main
"""
    profile_path.write_text(content, encoding="utf-8")
    return profile_path


def run_dbt_command(args: list[str], duckdb_path: Path | None = None, timeout: int = 180) -> dict[str, Any]:
    write_duckdb_profile(duckdb_path)
    dbt_bin = _find_dbt_executable()
    cmd = [dbt_bin, *args, "--profiles-dir", str(DBT_PROFILES_DIR), "--target", "duckdb", "--no-use-colors"]
    env = os.environ.copy()
    env["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    started = datetime.now(timezone.utc)
    proc = subprocess.run(
        cmd,
        cwd=str(DBT_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    elapsed_sec = round((datetime.now(timezone.utc) - started).total_seconds(), 2)
    return {
        "command": f"dbt {' '.join(args)}",
        "returncode": proc.returncode,
        "elapsed_sec": elapsed_sec,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-2000:],
        "ok": proc.returncode == 0,
    }


def run_full_dbt_build(duckdb_path: Path | None = None) -> dict[str, Any]:
    """Execute `dbt build` (snapshots -> models -> tests in topological DAG order)."""
    build_res = run_dbt_command(["build"], duckdb_path=duckdb_path)
    summary = parse_dbt_artifacts()
    return {
        "ok": bool(build_res["ok"]),
        "steps": [build_res],
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "tests_summary": summary["tests_summary"],
    }


def parse_dbt_artifacts() -> dict[str, Any]:
    """Parse target/manifest.json + target/run_results.json into UI-friendly lineage & tests."""
    target_dir = DBT_DIR / "target"
    manifest_path = target_dir / "manifest.json"
    results_path = target_dir / "run_results.json"

    nodes_out: list[dict[str, Any]] = []
    edges_out: list[dict[str, str]] = []
    tests_out: list[dict[str, Any]] = []

    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Include sources + models + snapshots
        all_items = {}
        all_items.update(manifest.get("sources", {}))
        all_items.update(manifest.get("nodes", {}))

        status_by_id: dict[str, dict[str, Any]] = {}
        if results_path.exists():
            rr = json.loads(results_path.read_text(encoding="utf-8"))
            for r in rr.get("results", []):
                status_by_id[r["unique_id"]] = {
                    "status": r.get("status", "unknown"),
                    "exec_time": round(float(r.get("execution_time", 0.0)), 3),
                    "message": r.get("message") or "",
                    "failures": r.get("failures"),
                }

        for uid, node in all_items.items():
            rtype = node.get("resource_type")
            if rtype in ("model", "snapshot", "source"):
                fqn = node.get("fqn", [])
                layer = "source" if rtype == "source" else ("snapshot" if rtype == "snapshot" else (fqn[1] if len(fqn) > 1 else "other"))
                res_info = status_by_id.get(uid, {})
                nodes_out.append(
                    {
                        "id": uid,
                        "name": node.get("name"),
                        "resource_type": rtype,
                        "layer": layer,
                        "description": node.get("description") or "",
                        "materialization": (node.get("config") or {}).get("materialized", rtype),
                        "last_status": res_info.get("status", "built"),
                        "exec_time": res_info.get("exec_time", 0.0),
                    }
                )
                for dep in (node.get("depends_on") or {}).get("nodes", []):
                    if dep.startswith(("source.offerpulse.", "model.offerpulse.", "snapshot.offerpulse.")):
                        edges_out.append({"source": dep, "target": uid})
            elif rtype == "test":
                res_info = status_by_id.get(uid, {})
                name = node.get("name", "")
                test_kind = "singular" if "assert_" in name else "generic"
                tests_out.append(
                    {
                        "id": uid,
                        "name": name,
                        "kind": test_kind,
                        "status": res_info.get("status", "not_run"),
                        "failures": res_info.get("failures"),
                        "exec_time": res_info.get("exec_time", 0.0),
                        "message": res_info.get("message", ""),
                    }
                )

    passed = sum(1 for t in tests_out if t["status"] == "pass")
    warned = sum(1 for t in tests_out if t["status"] == "warn")
    failed = sum(1 for t in tests_out if t["status"] in ("fail", "error"))

    return {
        "has_manifest": manifest_path.exists(),
        "nodes": nodes_out,
        "edges": edges_out,
        "tests": tests_out,
        "tests_summary": {
            "total": len(tests_out),
            "passed": passed,
            "warned": warned,
            "failed": failed,
        },
    }
