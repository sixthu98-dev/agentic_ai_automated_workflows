import hashlib, hmac, json
from pathlib import Path
from verification.milestone_evidence import validate_evidence_bundle, verify_canonical_bytes_integrity

HEAD = "0123456789abcdef0123456789abcdef01234567"
IMAGE = "registry.example/aras@sha256:" + "a" * 64

def make_bundle(root: Path, skipped: bool = False) -> None:
    skip_xml = '<skipped message="skip"/>' if skipped else ""
    skipped_count = "1" if skipped else "0"
    junit = root / "junit.xml"
    junit.write_text(
        '<testsuites tests="1" failures="0" errors="0" skipped="' + skipped_count + '">'
        '<testsuite name="gate" tests="1" failures="0" errors="0" skipped="' + skipped_count + '">'
        '<properties><property name="trace_id" value="trace-1"/>'
        '<property name="gate_id" value="EV-M1-01"/><property name="evidence_id" value="ev-1"/>'
        '<property name="head_sha" value="' + HEAD + '"/><property name="image_digest" value="' + IMAGE + '"/>'
        '</properties><testcase classname="tests.gate" name="test_ok">' + skip_xml +
        '</testcase></testsuite></testsuites>', encoding="utf-8")
    record = {"schema_version":"1.0","evidence_id":"ev-1","gate_id":"EV-M1-01","trace_id":"trace-1",
              "head_sha":HEAD,"image_digest":IMAGE,"status":"VERIFIED",
              "started_at":"2026-12-14T23:00:00Z","finished_at":"2026-12-14T23:01:00Z",
              "artifacts":[{"path":"junit.xml","sha256":hashlib.sha256(junit.read_bytes()).hexdigest()}],
              "assertions":{"tests":1,"failures":0,"errors":0,"skipped":int(skipped_count)}}
    (root / "evidence_record.json").write_text(json.dumps(record), encoding="utf-8")

def validate(root):
    return validate_evidence_bundle(root, junit_path="junit.xml",
                                    expected_head_sha=HEAD, expected_image_digest=IMAGE)

def test_valid_bundle_verifies(tmp_path):
    make_bundle(tmp_path)
    assert validate(tmp_path).verified

def test_skipped_case_is_blocked(tmp_path):
    make_bundle(tmp_path, skipped=True)
    result = validate(tmp_path)
    assert result.status == "BLOCKED" and "skipped" in result.errors[0]

def test_tampered_artifact_is_blocked(tmp_path):
    make_bundle(tmp_path)
    (tmp_path / "junit.xml").write_text("<testsuite/>")
    assert validate(tmp_path).status == "BLOCKED"

def test_missing_trace_binding_is_blocked(tmp_path):
    make_bundle(tmp_path)
    path = tmp_path / "junit.xml"
    path.write_text(path.read_text().replace('<property name="gate_id" value="EV-M1-01"/>', ""))
    record_path = tmp_path / "evidence_record.json"
    record = json.loads(record_path.read_text())
    record["artifacts"][0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    record_path.write_text(json.dumps(record))
    assert validate(tmp_path).status == "BLOCKED"

def test_sha_and_hmac_over_canonical_bytes():
    payload, key = b'{"a":1,"b":2}', b"test-key"
    assert verify_canonical_bytes_integrity(
        payload, expected_sha256=hashlib.sha256(payload).hexdigest(),
        expected_hmac_sha256=hmac.new(key, payload, hashlib.sha256).hexdigest(), key=key)
    assert not verify_canonical_bytes_integrity(
        payload, expected_sha256="0"*64,
        expected_hmac_sha256=hmac.new(key, payload, hashlib.sha256).hexdigest(), key=key)
