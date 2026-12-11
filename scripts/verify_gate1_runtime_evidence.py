"""Validate and summarize Gate 1 component-runtime test evidence."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    expected_sha = os.environ.get("EXPECTED_SOURCE_SHA", "").strip()
    evidence_dir = Path(os.environ.get(
        "GATE1_RUNTIME_EVIDENCE_DIR", "artifacts/gate1-runtime"
    ))
    junit_path = evidence_dir / "junit.xml"
    if len(expected_sha) != 40 or any(
        char not in "0123456789abcdef" for char in expected_sha.lower()
    ):
        raise SystemExit("EXPECTED_SOURCE_SHA must be a full 40-character commit SHA")
    if not junit_path.is_file() or junit_path.stat().st_size == 0:
        raise SystemExit("runtime component JUnit evidence is missing or empty")

    root = ET.parse(junit_path).getroot()
    if root.tag not in {"testsuite", "testsuites"}:
        raise SystemExit("JUnit root must be testsuite or testsuites")
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(suite.attrib.get("tests", "0")) for suite in suites)
    failures = sum(int(suite.attrib.get("failures", "0")) for suite in suites)
    errors = sum(int(suite.attrib.get("errors", "0")) for suite in suites)
    skipped = sum(int(suite.attrib.get("skipped", "0")) for suite in suites)
    if tests == 0 or failures or errors or skipped:
        raise SystemExit(
            f"runtime JUnit not clean: tests={tests}, failures={failures}, "
            f"errors={errors}, skipped={skipped}"
        )

    report = {
        "source_sha": expected_sha,
        "evidence_class": "COMPONENT_RUNTIME_TESTS_WITH_SYNTHETIC_DEPENDENCIES",
        "test_scope": "GitHubCredentialProvider, InstallationTokenCache, IPL GitHubOperationPolicy, and GitHubToolGateway with synthetic adapters",
        "test_count": tests,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "junit_path": str(junit_path),
        "junit_sha256": hashlib.sha256(junit_path.read_bytes()).hexdigest(),
        "gate_b_status": "COMPONENT_TESTS_PASS_FULL_RUNTIME_NOT_PROVEN",
        "limitations": [
            "No live GitHub Enterprise policy retrieval",
            "No production credentials or external GitHub API calls",
            "No production-backed OIDC, Enterprise policy, GitHub executor, or deployment integration proof",
            "No independent reviewer acceptance",
        ],
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "runtime-verification-report.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
