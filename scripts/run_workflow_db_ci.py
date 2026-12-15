"""Run focused governance gates and persist their execution evidence."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "test-evidence"
RESULTS_PATH = EVIDENCE / "gate-results.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def workflow_context() -> dict[str, Any]:
    is_github_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    event_name = os.environ.get("GITHUB_EVENT_NAME") if is_github_actions else "local"
    pull_request = None
    if event_name == "pull_request":
        pull_request = {
            "number": os.environ.get("AUDIT_PR_NUMBER"),
            "base_ref": os.environ.get("AUDIT_PR_BASE_REF"),
            "head_sha": os.environ.get("AUDIT_PR_HEAD_SHA"),
        }
    return {
        "source": "github_actions" if is_github_actions else "local",
        "event_name": event_name,
        "repository": os.environ.get("GITHUB_REPOSITORY"),
        "workflow": os.environ.get("GITHUB_WORKFLOW"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "actor": os.environ.get("GITHUB_ACTOR"),
        "ref": os.environ.get("GITHUB_REF"),
        "commit_sha": os.environ.get("GITHUB_SHA"),
        "pull_request": pull_request,
    }


def write_json(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def clear_stale_evidence() -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    generated_names = {
        "gate-results.json",
        "gate-results.json.tmp",
        "verification-report.json",
        "verification-report.json.tmp",
    }
    for path in EVIDENCE.iterdir():
        if path.is_file() and (path.suffix == ".xml" or path.name in generated_names):
            path.unlink()


def merge_junit_files(paths: list[Path], destination: Path) -> None:
    suites: list[ET.Element] = []
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for path in paths:
        if not path.is_file():
            continue
        parsed = ET.parse(path).getroot()
        children = (
            [parsed]
            if parsed.tag == "testsuite"
            else list(parsed.findall("testsuite"))
        )
        for suite in children:
            suites.append(suite)
            for key in totals:
                totals[key] += int(suite.attrib.get(key, "0"))
    root = ET.Element("testsuites", {key: str(value) for key, value in totals.items()})
    root.extend(suites)
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)


def run_gate(
    results: dict[str, Any],
    name: str,
    command: list[str],
    junit_path: str,
    extra_env: dict[str, str] | None = None,
) -> int:
    print("+", " ".join(command), flush=True)
    environment = os.environ.copy()
    if extra_env:
        environment.update(extra_env)
    try:
        completed = subprocess.run(command, cwd=ROOT, env=environment, check=False)
        return_code = completed.returncode
        entry = {
            "status": "PASS" if return_code == 0 else "FAIL",
            "return_code": return_code,
            "command": command,
            "junit_path": junit_path,
        }
    except OSError as exc:
        return_code = 127
        entry = {
            "status": "FAIL",
            "return_code": return_code,
            "command": command,
            "junit_path": junit_path,
            "execution_error": str(exc),
        }
    results["gates"][name] = entry
    write_json(RESULTS_PATH, results)
    return return_code


def main() -> int:
    clear_stale_evidence()
    results: dict[str, Any] = {
        "schema_version": "1.0",
        "execution_id": str(uuid.uuid4()),
        "execution_status": "RUNNING",
        "source_sha": os.environ.get("GITHUB_SHA"),
        "workflow_context": workflow_context(),
        "started_at": utc_now(),
        "gates": {
            "protocol_message_contract": {"status": "NOT_RUN"},
            "eval_batch_slo": {"status": "NOT_RUN"},
            "perplexity_provider_adapter": {"status": "NOT_RUN"},
            "node_smoke": {"status": "NOT_RUN"},
            "linux_secret_service_github_governance": {"status": "NOT_RUN"},
            "git_credential_helper": {"status": "NOT_RUN"},
        },
    }
    write_json(RESULTS_PATH, results)

    protocol_xml = EVIDENCE / "protocol-message-contract.xml"
    eval_xml = EVIDENCE / "eval-batch-slo.xml"
    provider_xml = EVIDENCE / "perplexity-provider-adapter.xml"
    secret_service_xml = EVIDENCE / "linux-secret-service-github-governance.xml"
    git_helper_xml = EVIDENCE / "git-credential-helper.xml"
    node_xml = "artifacts/test-evidence/node-client.xml"
    failures = 0

    gates = [
        (
            "protocol_message_contract",
            "artifacts/test-evidence/protocol-message-contract.xml",
            "tests/test_protocol_message_contract.py",
            protocol_xml,
        ),
        (
            "eval_batch_slo",
            "artifacts/test-evidence/eval-batch-slo.xml",
            "tests/test_eval_batch_slo.py",
            eval_xml,
        ),
        (
            "perplexity_provider_adapter",
            "artifacts/test-evidence/perplexity-provider-adapter.xml",
            "tests/test_perplexity_provider_adapter.py",
            provider_xml,
        ),
        (
            "linux_secret_service_github_governance",
            "artifacts/test-evidence/linux-secret-service-github-governance.xml",
            "tests/test_linux_secret_service_github_governance.py",
            secret_service_xml,
        ),
        (
            "git_credential_helper",
            "artifacts/test-evidence/git-credential-helper.xml",
            "tests/test_git_credential_helper.py",
            git_helper_xml,
        ),
    ]
    for name, junit_path, test_path, output_path in gates:
        return_code = run_gate(
            results,
            name,
            [
                sys.executable,
                "-m",
                "pytest",
                test_path,
                "-v",
                f"--junitxml={output_path}",
            ],
            junit_path,
        )
        failures += int(return_code != 0)

    return_code = run_gate(
        results,
        "node_smoke",
        ["npm", "run", "test:ci"],
        node_xml,
        {"TEST_EVIDENCE_DIR": str(EVIDENCE)},
    )
    failures += int(return_code != 0)

    try:
        merge_junit_files(
            [protocol_xml, eval_xml, provider_xml, secret_service_xml, git_helper_xml],
            EVIDENCE / "pytest.xml",
        )
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"Unable to create aggregate Python JUnit: {exc}", file=sys.stderr)
        failures += 1

    results["execution_status"] = "COMPLETED"
    results["finished_at"] = utc_now()
    write_json(RESULTS_PATH, results)

    report_command = [sys.executable, "scripts/ci_extra_checks.py"]
    print("+", " ".join(report_command), flush=True)
    try:
        report_result = subprocess.run(report_command, cwd=ROOT, check=False)
        failures += int(report_result.returncode != 0)
    except OSError as exc:
        print(f"Unable to create verification report: {exc}", file=sys.stderr)
        failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
