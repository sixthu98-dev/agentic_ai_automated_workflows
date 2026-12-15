"""Fail-closed validation of CI traceability YAML against repository sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAPPING = ROOT / "ci" / "workflow-traceability.yaml"
DEFAULT_REPORT = ROOT / "artifacts" / "test-evidence" / "traceability-validation.json"


class TraceabilityError(ValueError):
    """Raised when a mapping edge cannot be proven from repository sources."""


def _read_text(root: Path, relative: str, errors: list[str]) -> str | None:
    path = root / relative
    if not path.is_file():
        errors.append(f"missing source file: {relative}")
        return None
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"cannot read {relative}: {exc}")
        return None


def _git_blob_sha1(content: bytes) -> str:
    header = f"blob {len(content)}\0".encode("ascii")
    import hashlib

    return hashlib.sha1(header + content).hexdigest()


def validate_mapping(mapping: Any, root: Path = ROOT) -> dict[str, Any]:
    errors: list[str] = []
    checked: list[str] = []
    if not isinstance(mapping, dict) or mapping.get("schema_version") != "1.0":
        return {"status": "FAIL", "checked": checked, "errors": ["mapping must be an object with schema_version '1.0'"]}

    workflow = mapping.get("workflow")
    if not isinstance(workflow, dict):
        return {"status": "FAIL", "checked": checked, "errors": ["workflow object is required"]}
    workflow_path = workflow.get("path")
    if not isinstance(workflow_path, str) or not workflow_path:
        return {"status": "FAIL", "checked": checked, "errors": ["workflow.path is required"]}
    source_ref = workflow.get("source_ref")
    if not isinstance(source_ref, str) or len(source_ref) != 40 or any(char not in "0123456789abcdef" for char in source_ref):
        errors.append("workflow.source_ref must be a full lowercase 40-character commit SHA")
    workflow_text = _read_text(root, workflow_path, errors)
    workflow_bytes = (root / workflow_path).read_bytes() if (root / workflow_path).is_file() else b""
    expected_blob = workflow.get("blob_sha1")
    if workflow_text is not None:
        actual_blob = _git_blob_sha1(workflow_bytes)
        if not isinstance(expected_blob, str) or actual_blob != expected_blob:
            errors.append(f"workflow blob SHA mismatch: expected {expected_blob!r}, actual {actual_blob}")
        try:
            parsed_workflow = yaml.safe_load(workflow_text)
        except yaml.YAMLError as exc:
            parsed_workflow = None
            errors.append(f"workflow YAML is invalid: {exc}")
    else:
        parsed_workflow = None

    jobs = parsed_workflow.get("jobs") if isinstance(parsed_workflow, dict) else None
    if not isinstance(jobs, dict):
        errors.append("workflow YAML must define a jobs mapping")
        jobs = {}

    checks = mapping.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("checks must be a non-empty list")
        checks = []
    seen_ids: set[str] = set()

    for index, check in enumerate(checks):
        label = f"checks[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{label} must be an object")
            continue
        check_id = check.get("check_id")
        if not isinstance(check_id, str) or not check_id.strip():
            errors.append(f"{label}.check_id is required")
            continue
        if check_id in seen_ids:
            errors.append(f"duplicate check_id: {check_id}")
        seen_ids.add(check_id)
        job_id = check.get("job_id")
        job = jobs.get(job_id) if isinstance(job_id, str) else None
        if not isinstance(job, dict):
            errors.append(f"{check_id}: workflow job not found: {job_id!r}")
            continue
        steps = job.get("steps")
        if not isinstance(steps, list):
            errors.append(f"{check_id}: job {job_id} has no steps list")
            continue
        step_name = check.get("step_name")
        step = next((item for item in steps if isinstance(item, dict) and item.get("name") == step_name), None)
        if step is None:
            errors.append(f"{check_id}: workflow step not found: {step_name!r}")
            continue
        run_text = step.get("run", "")
        if not isinstance(run_text, str):
            run_text = ""
        for fragment in check.get("command_contains", []):
            if not isinstance(fragment, str) or fragment not in run_text:
                errors.append(f"{check_id}: step command missing fragment {fragment!r}")

        for source in check.get("source_paths", []):
            if not isinstance(source, str) or not (root / source).exists():
                errors.append(f"{check_id}: missing test/source path: {source!r}")
        runner = check.get("runner")
        runner_text = ""
        if runner is not None:
            if not isinstance(runner, dict) or not isinstance(runner.get("path"), str):
                errors.append(f"{check_id}: runner.path must be provided")
            else:
                runner_text = _read_text(root, runner["path"], errors) or ""
                for fragment in runner.get("contains", []):
                    if not isinstance(fragment, str) or fragment not in runner_text:
                        errors.append(f"{check_id}: runner {runner['path']} missing fragment {fragment!r}")
        for junit in check.get("junit_paths", []):
            if not isinstance(junit, str) or (junit not in run_text and Path(junit).name not in runner_text):
                errors.append(f"{check_id}: JUnit path is not declared by mapped step or runner: {junit!r}")
        for report_path in check.get("report_paths", []):
            if not isinstance(report_path, str) or Path(report_path).name not in runner_text:
                errors.append(f"{check_id}: report path is not declared by mapped runner: {report_path!r}")
        for pattern in check.get("junit_patterns", []):
            if not isinstance(pattern, str):
                errors.append(f"{check_id}: JUnit pattern must be a string")
        upload = check.get("upload")
        if upload is not None:
            if not isinstance(upload, dict):
                errors.append(f"{check_id}: upload must be an object")
            else:
                upload_step = next((item for item in steps if isinstance(item, dict) and item.get("name") == upload.get("step_name")), None)
                if upload_step is None:
                    errors.append(f"{check_id}: artifact upload step not found: {upload.get('step_name')!r}")
                else:
                    artifact_path = upload_step.get("with", {}).get("path", "") if isinstance(upload_step.get("with"), dict) else ""
                    expected_path = upload.get("path_contains")
                    if not isinstance(artifact_path, str) or not isinstance(expected_path, str) or expected_path not in artifact_path:
                        errors.append(f"{check_id}: upload path does not include {expected_path!r}")
        checked.append(check_id)

    return {
        "schema_version": "1.0",
        "status": "PASS" if not errors else "FAIL",
        "workflow_path": workflow_path,
        "workflow_blob_sha1": _git_blob_sha1(workflow_bytes) if workflow_bytes else None,
        "checks_total": len(checks),
        "checks_inspected": len(checked),
        "checked": checked,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    try:
        mapping = yaml.safe_load(args.mapping.read_text(encoding="utf-8"))
        report = validate_mapping(mapping)
    except (OSError, yaml.YAMLError) as exc:
        report = {"schema_version": "1.0", "status": "FAIL", "checked": [], "errors": [str(exc)]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
