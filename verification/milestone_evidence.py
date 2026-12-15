"""Fail-closed JUnit and EvidenceRecord validation for M1/M2 gates."""
from __future__ import annotations
import hashlib, hmac, json, re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

REQUIRED = {"trace_id", "gate_id", "evidence_id", "head_sha", "image_digest"}
GATES = {"EV-M1-01", "EV-M1-02", "EV-M1-03", "EV-M2-01", "EV-M2-02", "EV-M2-03", "EV-M2-04"}
SHA = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
IMAGE = re.compile(r"^.+@sha256:[0-9a-f]{64}$")
UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")

@dataclass(frozen=True)
class EvidenceValidation:
    status: str
    errors: tuple[str, ...]
    tests: int = 0
    failures: int = 0
    errors_count: int = 0
    skipped: int = 0
    @property
    def verified(self) -> bool:
        return self.status == "VERIFIED" and not self.errors

def verify_canonical_bytes_integrity(canonical_bytes: bytes, *, expected_sha256: str,
                                     expected_hmac_sha256: str, key: bytes) -> bool:
    """Verify SHA-256/HMAC over bytes already canonicalized by an RFC 8785 caller."""
    if not isinstance(canonical_bytes, bytes) or not isinstance(key, bytes) or not key:
        return False
    sha = hashlib.sha256(canonical_bytes).hexdigest()
    mac = hmac.new(key, canonical_bytes, hashlib.sha256).hexdigest()
    return (isinstance(expected_sha256, str) and isinstance(expected_hmac_sha256, str)
            and hmac.compare_digest(sha, expected_sha256)
            and hmac.compare_digest(mac, expected_hmac_sha256))

def _utc(value: Any) -> bool:
    if not isinstance(value, str) or not UTC.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
        return True
    except ValueError:
        return False

def _props(parent: ET.Element) -> dict[str, str] | None:
    nodes = parent.findall("./properties/property")
    if not nodes:
        return None
    result: dict[str, str] = {}
    for node in nodes:
        name, value = node.get("name"), node.get("value")
        if not name or value is None or name in result:
            raise ValueError("JUnit properties contain blank or duplicate names/values")
        result[name] = value
    if set(result) != REQUIRED:
        raise ValueError("JUnit properties must contain exactly the five required bindings")
    return result

def _junit(path: Path) -> tuple[list[dict[str, str]], dict[str, int]]:
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("DTD/entity declarations are prohibited")
    root = ET.fromstring(raw)
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("JUnit root must be testsuite or testsuites")
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if not suites:
        raise ValueError("JUnit report has no testsuite")
    root_props = _props(root) if root.tag == "testsuites" else None
    props_all: list[dict[str, str]] = []
    seen: set[str] = set()
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        props = _props(suite) or root_props
        if props is None:
            raise ValueError("JUnit testsuite lacks required trace bindings")
        props_all.append(props)
        cases = suite.findall("./testcase")
        if not cases:
            raise ValueError("JUnit testsuite is empty")
        direct = {"tests": len(cases), "failures": 0, "errors": 0, "skipped": 0}
        for case in cases:
            name, classname = case.get("name"), case.get("classname")
            if not name or not classname:
                raise ValueError("testcase requires classname and name")
            identity = classname + "::" + name
            if identity in seen:
                raise ValueError("duplicate testcase identity: " + identity)
            seen.add(identity)
            for child in list(case):
                if child.tag == "failure": direct["failures"] += 1
                elif child.tag == "error": direct["errors"] += 1
                elif child.tag == "skipped": direct["skipped"] += 1
        for key, actual in direct.items():
            declared = suite.get(key)
            if declared is None or not declared.isdigit() or int(declared) != actual:
                raise ValueError("JUnit testsuite @" + key + " counter mismatch")
            counts[key] += actual
    if root.tag == "testsuites":
        for key, actual in counts.items():
            declared = root.get(key)
            if declared is None or not declared.isdigit() or int(declared) != actual:
                raise ValueError("JUnit testsuites @" + key + " aggregate counter mismatch")
    if counts["tests"] == 0:
        raise ValueError("JUnit report declares zero tests")
    if len({json.dumps(p, sort_keys=True) for p in props_all}) != 1:
        raise ValueError("JUnit bindings conflict between suites")
    return props_all, counts

def validate_evidence_bundle(evidence_dir: str | Path, *, junit_path: str,
                             record_path: str = "evidence_record.json",
                             expected_head_sha: str, expected_image_digest: str) -> EvidenceValidation:
    base = Path(evidence_dir).resolve()
    errors: list[str] = []
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    try:
        record_file = base / record_path
        if record_file.is_symlink(): raise ValueError("EvidenceRecord symlink prohibited")
        record_file = record_file.resolve(strict=True)
        if base not in record_file.parents: raise ValueError("EvidenceRecord escapes bundle")
        record = json.loads(record_file.read_text(encoding="utf-8"))
        if not isinstance(record, dict): raise ValueError("EvidenceRecord must be an object")
        required = {"schema_version", "evidence_id", "gate_id", "trace_id", "head_sha",
                    "image_digest", "status", "started_at", "finished_at", "artifacts", "assertions"}
        if required - set(record): raise ValueError("EvidenceRecord missing required fields")
        if record["schema_version"] != "1.0": raise ValueError("unsupported EvidenceRecord version")
        if record["status"] != "VERIFIED": raise ValueError("EvidenceRecord is not VERIFIED")
        if record["gate_id"] not in GATES: raise ValueError("invalid gate_id")
        if not _utc(record["started_at"]) or not _utc(record["finished_at"]):
            raise ValueError("timestamps must be UTC RFC 3339")
        if record["finished_at"] < record["started_at"]: raise ValueError("finished_at precedes started_at")
        if record["head_sha"] != expected_head_sha or not GIT_SHA.fullmatch(record["head_sha"]):
            raise ValueError("head_sha mismatch")
        if record["image_digest"] != expected_image_digest or not IMAGE.fullmatch(record["image_digest"]):
            raise ValueError("image_digest mismatch")
        for key in ("trace_id", "evidence_id"):
            if not isinstance(record[key], str) or not record[key].strip(): raise ValueError(key + " is blank")
        artifacts = record["artifacts"]
        if not isinstance(artifacts, list) or not artifacts: raise ValueError("artifacts must be non-empty")
        artifact_paths: set[str] = set()
        for artifact in artifacts:
            if not isinstance(artifact, dict) or set(artifact) != {"path", "sha256"}:
                raise ValueError("artifact requires exactly path and sha256")
            relative = artifact["path"]
            if not isinstance(relative, str) or not relative or "\\" in relative:
                raise ValueError("invalid artifact path")
            posix = PurePosixPath(relative)
            if posix.is_absolute() or ".." in posix.parts or relative in artifact_paths:
                raise ValueError("artifact path traversal/duplicate")
            artifact_paths.add(relative)
            target = base.joinpath(*posix.parts)
            if target.is_symlink(): raise ValueError("symlink artifact prohibited")
            target = target.resolve(strict=True)
            if base not in target.parents or not target.is_file(): raise ValueError("artifact missing or outside bundle")
            if not isinstance(artifact["sha256"], str) or not SHA.fullmatch(artifact["sha256"]):
                raise ValueError("artifact digest must be lowercase SHA-256")
            actual = hashlib.sha256(target.read_bytes()).hexdigest()
            if not hmac.compare_digest(actual, artifact["sha256"]):
                raise ValueError("artifact digest mismatch: " + relative)
        assertions = record["assertions"]
        if not isinstance(assertions, dict) or set(assertions) != set(counts):
            raise ValueError("assertions must contain tests/failures/errors/skipped")
        for key, value in assertions.items():
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError("assertion counter invalid: " + key)
        junit_file = base / junit_path
        if junit_file.is_symlink(): raise ValueError("JUnit symlink prohibited")
        junit_file = junit_file.resolve(strict=True)
        if base not in junit_file.parents: raise ValueError("JUnit path escapes bundle")
        props, counts = _junit(junit_file)
        for binding in props:
            for key in REQUIRED:
                if binding[key] != record[key]: raise ValueError("JUnit/EvidenceRecord binding mismatch: " + key)
        if assertions != counts: raise ValueError("EvidenceRecord counters do not match JUnit")
        if any(counts[k] for k in ("failures", "errors", "skipped")):
            raise ValueError("JUnit contains failures, errors, or skipped testcases")
        if junit_path not in artifact_paths: raise ValueError("JUnit is not listed as an artifact")
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError, ET.ParseError) as exc:
        errors.append(str(exc))
    return EvidenceValidation("VERIFIED" if not errors else "BLOCKED", tuple(errors),
                              counts["tests"], counts["failures"], counts["errors"], counts["skipped"])
