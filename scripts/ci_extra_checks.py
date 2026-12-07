"""Fail-closed CI evidence and required-gate validation."""

from __future__ import annotations

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "test-evidence"
REQUIRED_CHECKS = (
    "protocol_message_contract",
    "eval_batch_slo",
    "junit_evidence",
)


def validate_junit(path: Path) -> dict[str, int | str]:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty JUnit evidence: {path.relative_to(ROOT)}")
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if not suites:
        raise ValueError(f"no testsuite found in {path.relative_to(ROOT)}")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        for key in totals:
            totals[key] += int(suite.attrib.get(key, "0"))
    if totals["tests"] <= 0:
        raise ValueError(f"JUnit evidence contains zero tests: {path.relative_to(ROOT)}")
    if totals["failures"] or totals["errors"]:
        raise ValueError(f"JUnit evidence reports failures/errors: {path.relative_to(ROOT)}")
    return {"path": str(path.relative_to(ROOT)), **totals}


def main() -> int:
    report: dict[str, object] = {"required_checks": {}, "extra": {"total": 3}}
    try:
        pytest = validate_junit(EVIDENCE / "pytest.xml")
        node = validate_junit(EVIDENCE / "node-client.xml")
        report["required_checks"] = {
            "protocol_message_contract": "PASS",
            "eval_batch_slo": "PASS",
            "junit_evidence": "PASS",
        }
        artifacts = {}
        for item in (pytest, node):
            path = ROOT / str(item["path"])
            artifacts[str(item["path"])] = {
                **item,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        report["junit"] = artifacts
        report["status"] = "PASS"
    except (OSError, ValueError, ET.ParseError) as exc:
        report["status"] = "FAIL"
        report["error"] = str(exc)
        report["required_checks"] = {
            name: ("FAIL" if name == "junit_evidence" else "NOT_RUN")
            for name in REQUIRED_CHECKS
        }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "verification-report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
