"""Fail-closed CI gate attestation and JUnit evidence validation."""

from __future__ import annotations

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "test-evidence"
REQUIRED_CHECKS = (
    "protocol_message_contract",
    "eval_batch_slo",
    "perplexity_provider_adapter",
    "linux_secret_service_github_governance",
    "git_credential_helper",
    "junit_evidence",
)
GATE_FILES = {
    "protocol_message_contract": "protocol-message-contract.xml",
    "eval_batch_slo": "eval-batch-slo.xml",
    "perplexity_provider_adapter": "perplexity-provider-adapter.xml",
    "linux_secret_service_github_governance": "linux-secret-service-github-governance.xml",
    "git_credential_helper": "git-credential-helper.xml",
    "node_smoke": "node-client.xml",
}
JUNIT_FILES = (
    "protocol-message-contract.xml",
    "eval-batch-slo.xml",
    "perplexity-provider-adapter.xml",
    "linux-secret-service-github-governance.xml",
    "git-credential-helper.xml",
    "node-client.xml",
    "pytest.xml",
)


def validate_junit(path: Path, root: Path = ROOT) -> dict[str, int | str]:
    relative = str(path.relative_to(root))
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty JUnit evidence: {relative}")
    parsed = ET.parse(path).getroot()
    suites = [parsed] if parsed.tag == "testsuite" else list(parsed.iter("testsuite"))
    if not suites:
        raise ValueError(f"no testsuite found in {relative}")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        for key in totals:
            totals[key] += int(suite.attrib.get(key, "0"))
    if totals["tests"] <= 0:
        raise ValueError(f"JUnit evidence contains zero tests: {relative}")
    if totals["failures"] or totals["errors"]:
        raise ValueError(f"JUnit evidence reports failures/errors: {relative}")
    return {"path": relative, **totals}


def _gate_status(
    gates: Mapping[str, Any], name: str, expected_junit: str
) -> str:
    entry = gates.get(name)
    if not isinstance(entry, Mapping):
        return "NOT_RUN"
    status = entry.get("status")
    if status == "NOT_RUN":
        return "NOT_RUN"
    if status != "PASS" or entry.get("return_code") != 0:
        return "FAIL"
    if entry.get("junit_path") != expected_junit:
        return "FAIL"
    return "PASS"


def _workflow_context_error(
    context: Any, source_sha: Any
) -> str | None:
    if not isinstance(context, Mapping):
        return "workflow_context is missing or is not an object"
    if context.get("source") == "local":
        return None
    if context.get("source") != "github_actions":
        return "workflow_context.source is unsupported"

    required = (
        "event_name",
        "repository",
        "workflow",
        "run_id",
        "run_attempt",
        "actor",
        "ref",
        "commit_sha",
    )
    if any(not isinstance(context.get(name), str) or not context[name] for name in required):
        return "workflow_context is missing required GitHub Actions provenance"
    if context.get("commit_sha") != source_sha:
        return "workflow_context.commit_sha does not match source_sha"

    pull_request = context.get("pull_request")
    if context["event_name"] == "pull_request":
        if not isinstance(pull_request, Mapping) or any(
            not isinstance(pull_request.get(name), str) or not pull_request[name]
            for name in ("number", "base_ref", "head_sha")
        ):
            return "workflow_context is missing pull request provenance"
    elif pull_request is not None:
        return "workflow_context has unexpected pull request provenance"
    return None


def build_verification_report(
    gate_results: Any, evidence_dir: Path, root: Path = ROOT
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "status": "FAIL",
        "required_checks": {name: "NOT_RUN" for name in REQUIRED_CHECKS},
        "supplemental_checks": {"node_smoke": "NOT_RUN"},
        "extra": {"total": 6},
        "junit": {},
        "errors": [],
    }
    if not isinstance(gate_results, Mapping):
        report["errors"].append("gate-results.json is missing or is not an object")
        report["required_checks"]["junit_evidence"] = "FAIL"
        return report
    if gate_results.get("schema_version") != "1.0":
        report["errors"].append("unsupported gate-results schema_version")
        report["required_checks"]["junit_evidence"] = "FAIL"
        return report
    if gate_results.get("execution_status") != "COMPLETED":
        report["errors"].append("gate execution did not complete")
        report["required_checks"]["junit_evidence"] = "FAIL"
        return report

    context_error = _workflow_context_error(
        gate_results.get("workflow_context"), gate_results.get("source_sha")
    )
    if context_error:
        report["errors"].append(context_error)
        report["required_checks"]["junit_evidence"] = "FAIL"
        return report
    report["execution"] = {
        "execution_id": gate_results.get("execution_id"),
        "source_sha": gate_results.get("source_sha"),
        "workflow_context": gate_results["workflow_context"],
    }

    gates = gate_results.get("gates")
    if not isinstance(gates, Mapping):
        gates = {}
        report["errors"].append("gate-results.gates is missing or is not an object")

    for name, junit_name in GATE_FILES.items():
        destination = (
            report["supplemental_checks"]
            if name == "node_smoke"
            else report["required_checks"]
        )
        destination[name] = _gate_status(
            gates,
            name,
            f"artifacts/test-evidence/{junit_name}",
        )

    required_gate_statuses = (
        report["required_checks"]["protocol_message_contract"],
        report["required_checks"]["eval_batch_slo"],
        report["required_checks"]["perplexity_provider_adapter"],
        report["required_checks"]["linux_secret_service_github_governance"],
        report["required_checks"]["git_credential_helper"],
        report["supplemental_checks"]["node_smoke"],
    )
    if any(status != "PASS" for status in required_gate_statuses):
        report["required_checks"]["junit_evidence"] = (
            "FAIL" if "FAIL" in required_gate_statuses else "NOT_RUN"
        )
        report["errors"].append(
            "JUnit evidence cannot pass unless each test command has a PASS attestation"
        )
        return report

    try:
        for name in JUNIT_FILES:
            path = evidence_dir / name
            item = validate_junit(path, root=root)
            item["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            report["junit"][name] = item
    except (OSError, ValueError, ET.ParseError) as exc:
        report["required_checks"]["junit_evidence"] = "FAIL"
        report["errors"].append(str(exc))
        return report

    report["required_checks"]["junit_evidence"] = "PASS"
    report["status"] = "PASS"
    return report


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    gate_results_path = EVIDENCE / "gate-results.json"
    try:
        gate_results = json.loads(gate_results_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        gate_results = None
        load_error = str(exc)
    else:
        load_error = None

    report = build_verification_report(gate_results, EVIDENCE)
    if load_error:
        report["errors"].append(f"unable to load gate-results.json: {load_error}")
        report["required_checks"]["junit_evidence"] = "FAIL"
        report["status"] = "FAIL"
    if gate_results_path.is_file():
        report["gate_results_sha256"] = hashlib.sha256(
            gate_results_path.read_bytes()
        ).hexdigest()

    report_path = EVIDENCE / "verification-report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
