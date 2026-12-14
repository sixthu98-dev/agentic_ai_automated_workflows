"""Run native ARAS conformance per framework and fail closed on blocked evidence."""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "aras-native-conformance"
TEST_FILE = "tests/native/test_aras_native_conformance.py"
RUNTIMES = ("langgraph", "openai_agents", "google_adk")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def junit_counts(path: Path) -> dict[str, int]:
    if not path.is_file():
        return {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    return {
        key: sum(int(suite.attrib.get(key, "0")) for suite in suites)
        for key in ("tests", "failures", "errors", "skipped")
    }


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    for pattern in ("*-junit.xml", "aras-native-conformance-report.json"):
        for path in EVIDENCE.glob(pattern):
            path.unlink()

    aggregate: dict[str, object] = {
        "schema_version": "1.0",
        "suite": "ARAS Native Runtime Conformance",
        "repository": os.environ.get("GITHUB_REPOSITORY", "local"),
        "source_sha": os.environ.get("GITHUB_SHA"),
        "python_version": platform.python_version(),
        "started_at": utc_now(),
        "acceptance_scenarios": [
            "T1_tenant_isolation",
            "T2_unauthorized_tool_call_rejection",
            "T3_workflow_interruption_and_resume",
            "T4_recovery_after_driver_restart",
            "T5_idempotency_under_concurrency",
            "T6_audit_completeness_and_integrity",
        ],
    }
    results: dict[str, dict[str, object]] = {}
    overall_failure = False
    overall_blocked = False

    for runtime in RUNTIMES:
        junit = EVIDENCE / f"{runtime}-junit.xml"
        command = [
            sys.executable, "-m", "pytest", "-q", TEST_FILE,
            "-k", runtime, f"--junitxml={junit}",
        ]
        completed = subprocess.run(command, cwd=ROOT, check=False)
        counts = junit_counts(junit)

        if completed.returncode != 0 or counts["failures"] or counts["errors"]:
            status = "FAIL"
            overall_failure = True
        elif counts["tests"] != 6 or counts["skipped"]:
            status = "BLOCKED_NOT_EXECUTED" if counts["tests"] == 0 or counts["skipped"] == counts["tests"] else "PARTIAL_NOT_ACCEPTED"
            overall_blocked = True
        else:
            status = "PASS"

        results[runtime] = {
            "status": status,
            "exit_code": completed.returncode,
            "counts": counts,
            "junit": str(junit.relative_to(ROOT)),
            "native_sdk_execution": counts["tests"] > 0 and counts["skipped"] < counts["tests"],
            "six_scenario_acceptance": status == "PASS" and counts["tests"] == 6,
        }

    statuses = [str(item["status"]) for item in results.values()]
    if overall_failure:
        overall = "FAIL"
    elif overall_blocked:
        overall = "BLOCKED_NOT_EXECUTED"
    elif all(status == "PASS" for status in statuses):
        overall = "PASS"
    else:
        overall = "FAIL"

    aggregate["runtimes"] = results
    aggregate["finished_at"] = utc_now()
    aggregate["overall_status"] = overall
    aggregate["acceptance_met"] = overall == "PASS" and all(
        bool(item["six_scenario_acceptance"]) for item in results.values()
    )
    # The test harness can publish evidence but can never grant production approval.
    aggregate["production_approval"] = "NOT_GRANTED"

    target = EVIDENCE / "aras-native-conformance-report.json"
    target.write_text(json.dumps(aggregate, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(aggregate, indent=2))
    if overall_failure:
        return 1
    if overall_blocked:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
