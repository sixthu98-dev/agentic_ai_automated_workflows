from pathlib import Path

from scripts.ci_extra_checks import build_verification_report


def write_junit(path: Path, *, failures: int = 0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'<testsuites tests="1" failures="{failures}" errors="0">'
        f'<testsuite name="fixture" tests="1" failures="{failures}" errors="0">'
        '<testcase classname="fixture" name="case"/>'
        '</testsuite></testsuites>',
        encoding="utf-8",
    )


def valid_gate_results():
    return {
        "schema_version": "1.0",
        "execution_id": "test-execution",
        "execution_status": "COMPLETED",
        "workflow_context": {
            "source": "local",
            "event_name": "local",
            "pull_request": None,
        },
        "gates": {
            "protocol_message_contract": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/protocol-message-contract.xml",
            },
            "eval_batch_slo": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/eval-batch-slo.xml",
            },
            "perplexity_provider_adapter": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/perplexity-provider-adapter.xml",
            },
            "linux_secret_service_github_governance": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/linux-secret-service-github-governance.xml",
            },
            "git_credential_helper": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/git-credential-helper.xml",
            },
            "node_smoke": {
                "status": "PASS",
                "return_code": 0,
                "junit_path": "artifacts/test-evidence/node-client.xml",
            },
        },
    }


def populate_evidence(root: Path, *, node_failures: int = 0):
    evidence = root / "artifacts" / "test-evidence"
    for name in (
        "protocol-message-contract.xml",
        "eval-batch-slo.xml",
        "perplexity-provider-adapter.xml",
        "linux-secret-service-github-governance.xml",
        "git-credential-helper.xml",
        "pytest.xml",
    ):
        write_junit(evidence / name)
    write_junit(evidence / "node-client.xml", failures=node_failures)
    return evidence


def test_verification_report_binds_pass_to_actual_gate_results(tmp_path):
    evidence = populate_evidence(tmp_path)
    report = build_verification_report(valid_gate_results(), evidence, root=tmp_path)
    assert report["status"] == "PASS"
    assert report["extra"] == {"total": 6}
    assert report["required_checks"] == {
        "protocol_message_contract": "PASS",
        "eval_batch_slo": "PASS",
        "perplexity_provider_adapter": "PASS",
        "linux_secret_service_github_governance": "PASS",
        "git_credential_helper": "PASS",
        "junit_evidence": "PASS",
    }
    assert report["supplemental_checks"]["node_smoke"] == "PASS"
    assert report["execution"] == {
        "execution_id": "test-execution",
        "source_sha": None,
        "workflow_context": valid_gate_results()["workflow_context"],
    }


def test_verification_report_records_and_checks_pull_request_provenance(tmp_path):
    evidence = populate_evidence(tmp_path)
    results = valid_gate_results()
    results["source_sha"] = "commit-sha"
    results["workflow_context"] = {
        "source": "github_actions",
        "event_name": "pull_request",
        "repository": "example/project",
        "workflow": "Governed Engineering Control Loop",
        "run_id": "123",
        "run_attempt": "2",
        "actor": "contributor",
        "ref": "refs/pull/42/merge",
        "commit_sha": "commit-sha",
        "pull_request": {
            "number": "42",
            "base_ref": "main",
            "head_sha": "pr-head-sha",
        },
    }

    report = build_verification_report(results, evidence, root=tmp_path)

    assert report["status"] == "PASS"
    assert report["execution"]["workflow_context"] == results["workflow_context"]


def test_verification_report_fails_when_pull_request_provenance_is_incomplete(tmp_path):
    evidence = populate_evidence(tmp_path)
    results = valid_gate_results()
    results["workflow_context"] = {
        "source": "github_actions",
        "event_name": "pull_request",
        "repository": "example/project",
        "workflow": "Governed Engineering Control Loop",
        "run_id": "123",
        "run_attempt": "1",
        "actor": "contributor",
        "ref": "refs/pull/42/merge",
        "commit_sha": "commit-sha",
        "pull_request": {"number": "42", "base_ref": "main"},
    }
    results["source_sha"] = "commit-sha"

    report = build_verification_report(results, evidence, root=tmp_path)

    assert report["status"] == "FAIL"
    assert report["required_checks"]["junit_evidence"] == "FAIL"
    assert any("pull request provenance" in error for error in report["errors"])


def test_verification_report_does_not_pass_missing_gate_attestation(tmp_path):
    evidence = populate_evidence(tmp_path)
    results = valid_gate_results()
    del results["gates"]["protocol_message_contract"]
    report = build_verification_report(results, evidence, root=tmp_path)
    assert report["status"] == "FAIL"
    assert report["required_checks"]["protocol_message_contract"] == "NOT_RUN"
    assert report["required_checks"]["junit_evidence"] == "NOT_RUN"


def test_verification_report_denies_missing_provider_gate(tmp_path):
    evidence = populate_evidence(tmp_path)
    results = valid_gate_results()
    del results["gates"]["perplexity_provider_adapter"]
    report = build_verification_report(results, evidence, root=tmp_path)
    assert report["status"] == "FAIL"
    assert report["required_checks"]["perplexity_provider_adapter"] == "NOT_RUN"
    assert report["required_checks"]["junit_evidence"] == "NOT_RUN"


def test_verification_report_fails_when_node_junit_reports_failure(tmp_path):
    evidence = populate_evidence(tmp_path, node_failures=1)
    report = build_verification_report(valid_gate_results(), evidence, root=tmp_path)
    assert report["status"] == "FAIL"
    assert report["required_checks"]["junit_evidence"] == "FAIL"
    assert any("failures/errors" in error for error in report["errors"])
