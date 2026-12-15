from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import yaml

from scripts.validate_ci_traceability import validate_mapping


def git_blob_sha1(text: str) -> str:
    payload = text.encode()
    return hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()


def fixture(tmp_path: Path):
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "artifacts").mkdir()
    workflow_text = """name: CI
jobs:
  unit:
    steps:
      - name: Run tests
        run: python -m pytest tests/test_sample.py --junitxml=artifacts/unit.xml
      - name: Upload evidence
        uses: actions/upload-artifact@v4
        with:
          path: artifacts/
"""
    (tmp_path / ".github/workflows/ci.yml").write_text(workflow_text)
    (tmp_path / "tests/test_sample.py").write_text("def test_sample(): pass\n")
    (tmp_path / "scripts/runner.py").write_text("gate_id = 'sample'\n")
    mapping = {
        "schema_version": "1.0",
        "workflow": {
            "path": ".github/workflows/ci.yml",
            "source_ref": "1" * 40,
            "blob_sha1": git_blob_sha1(workflow_text),
        },
        "checks": [{
            "check_id": "sample-gate",
            "job_id": "unit",
            "step_name": "Run tests",
            "command_contains": ["tests/test_sample.py"],
            "source_paths": ["tests/test_sample.py"],
            "junit_paths": ["artifacts/unit.xml"],
            "runner": {"path": "scripts/runner.py", "contains": ["sample"]},
            "upload": {"step_name": "Upload evidence", "path_contains": "artifacts/"},
        }],
    }
    return mapping


def test_valid_mapping_passes(tmp_path):
    report = validate_mapping(fixture(tmp_path), root=tmp_path)
    assert report["status"] == "PASS"
    assert report["checks_inspected"] == 1


def test_stale_workflow_blob_sha_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["workflow"]["blob_sha1"] = "0" * 40
    report = validate_mapping(mapping, root=tmp_path)
    assert report["status"] == "FAIL"
    assert any("blob SHA mismatch" in item for item in report["errors"])


def test_missing_job_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["job_id"] = "missing"
    report = validate_mapping(mapping, root=tmp_path)
    assert any("workflow job not found" in item for item in report["errors"])


def test_missing_step_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["step_name"] = "missing"
    report = validate_mapping(mapping, root=tmp_path)
    assert any("workflow step not found" in item for item in report["errors"])


def test_missing_command_fragment_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["command_contains"] = ["not-in-workflow"]
    report = validate_mapping(mapping, root=tmp_path)
    assert any("step command missing" in item for item in report["errors"])


def test_missing_test_source_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["source_paths"] = ["tests/absent.py"]
    report = validate_mapping(mapping, root=tmp_path)
    assert any("missing test/source path" in item for item in report["errors"])


def test_unmapped_junit_output_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["junit_paths"] = ["artifacts/missing.xml"]
    report = validate_mapping(mapping, root=tmp_path)
    assert any("JUnit path is not declared" in item for item in report["errors"])


def test_missing_upload_path_fails(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"][0]["upload"]["path_contains"] = "wrong/"
    report = validate_mapping(mapping, root=tmp_path)
    assert any("upload path does not include" in item for item in report["errors"])


def test_duplicate_check_ids_fail(tmp_path):
    mapping = fixture(tmp_path)
    mapping["checks"].append(dict(mapping["checks"][0]))
    report = validate_mapping(mapping, root=tmp_path)
    assert any("duplicate check_id" in item for item in report["errors"])


def test_invalid_mapping_version_fails_closed():
    assert validate_mapping({"schema_version": "9.9"})["status"] == "FAIL"
