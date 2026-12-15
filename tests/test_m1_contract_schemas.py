import copy
import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_SCHEMA = json.loads((ROOT / "schemas/evidence-record.v1.json").read_text())
BINDING_SCHEMA = json.loads((ROOT / "schemas/m1-junit-binding.v1.json").read_text())
EXPECTATIONS = json.loads((ROOT / "config/m1-gate-expectations.json").read_text())
FORMAT_CHECKER = jsonschema.FormatChecker()

def evidence_record(gate_id: str, expected_tests: int) -> dict:
    return {
        "schema_version": "evidence-record.v1",
        "evidence_id": f"evidence-{gate_id.lower()}-001",
        "trace_id": f"trace-{gate_id.lower()}-001",
        "gate_id": gate_id,
        "repository": "sixthu98-dev/agentic_ai_automated_workflows",
        "head_sha": "0123456789abcdef0123456789abcdef01234567",
        "image_digest": "sha256:" + "a" * 64,
        "suite": {
            "name": "m1_fault_injection_suite",
            "version": "1.0.0",
            "expected_tests": expected_tests,
            "executed_tests": expected_tests,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
        },
        "artifacts": [{
            "path": f"junit/{gate_id}.xml",
            "sha256": "b" * 64,
            "size_bytes": 12345,
        }],
        "canonicalization": {
            "algorithm": "RFC8785-JCS",
            "canonical_sha256": "c" * 64,
            "manifest_sha256": "d" * 64,
        },
        "attestation": {
            "plane": "plane-3",
            "status": "ATTESTED",
            "attestor_id": "plane-3-attestor-ci",
        },
        "evidence_lock": {
            "status": "LOCKED",
            "locked_at_utc": "2026-12-15T00:00:00Z",
        },
        "verdict": "VERIFIED",
        "created_at_utc": "2026-12-15T00:01:00Z",
    }

def validate(schema: dict, instance: dict) -> None:
    jsonschema.validate(instance, schema, format_checker=FORMAT_CHECKER)

@pytest.mark.parametrize(("gate_id", "expected"), [
    ("EV-M1-01", 5),
    ("EV-M1-02", 4),
    ("EV-M1-03", 4),
])
def test_each_m1_gate_schema_accepts_its_exact_case_count(gate_id, expected):
    validate(EVIDENCE_SCHEMA, evidence_record(gate_id, expected))

@pytest.mark.parametrize(("gate_id", "wrong_count"), [
    ("EV-M1-01", 4),
    ("EV-M1-02", 5),
    ("EV-M1-03", 5),
])
def test_gate_case_count_mismatch_is_rejected(gate_id, wrong_count):
    with pytest.raises(jsonschema.ValidationError):
        validate(EVIDENCE_SCHEMA, evidence_record(gate_id, wrong_count))

def test_verified_record_requires_independent_attestation_and_evidence_lock():
    record = evidence_record("EV-M1-01", 5)
    record["attestation"]["status"] = "NOT_ATTESTED"
    with pytest.raises(jsonschema.ValidationError):
        validate(EVIDENCE_SCHEMA, record)
    record = evidence_record("EV-M1-01", 5)
    record["evidence_lock"]["status"] = "INCOMPLETE"
    with pytest.raises(jsonschema.ValidationError):
        validate(EVIDENCE_SCHEMA, record)

def test_unknown_evidence_record_field_is_rejected():
    record = evidence_record("EV-M1-01", 5)
    record["unreviewed_extension"] = True
    with pytest.raises(jsonschema.ValidationError):
        validate(EVIDENCE_SCHEMA, record)

def test_malformed_image_digest_is_rejected():
    record = evidence_record("EV-M1-01", 5)
    record["image_digest"] = "latest"
    with pytest.raises(jsonschema.ValidationError):
        validate(EVIDENCE_SCHEMA, record)

def test_junit_binding_requires_all_five_properties():
    binding = {
        "schema_version": "m1-junit-binding.v1",
        "junit_path": "junit/EV-M1-01.xml",
        "property_location": "testsuite",
        "properties": {
            "trace_id": "trace-ev-m1-01",
            "gate_id": "EV-M1-01",
            "evidence_id": "evidence-ev-m1-01",
            "head_sha": "0123456789abcdef0123456789abcdef01234567",
            "image_digest": "sha256:" + "a" * 64,
        },
        "expected_tests": 5,
        "counts": {"tests": 5, "failures": 0, "errors": 0, "skipped": 0},
    }
    validate(BINDING_SCHEMA, binding)
    invalid = copy.deepcopy(binding)
    del invalid["properties"]["trace_id"]
    with pytest.raises(jsonschema.ValidationError):
        validate(BINDING_SCHEMA, invalid)

def test_m1_gate_expectations_are_explicit_and_total_thirteen():
    gates = EXPECTATIONS["gates"]
    assert set(gates) == {"EV-M1-01", "EV-M1-02", "EV-M1-03"}
    assert [gates[key]["expected_tests"] for key in sorted(gates)] == [5, 4, 4]
    assert sum(item["expected_tests"] for item in gates.values()) == 13
    assert EXPECTATIONS["total_expected_tests"] == 13
